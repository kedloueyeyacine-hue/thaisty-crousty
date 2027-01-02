import os, re, json, time, math, hmac, shutil, hashlib, secrets, sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs

ROOT = Path(__file__).parent
DATA = Path(os.environ.get("DATA_DIR", ROOT / "data")); IMG = DATA / "images"; IMG.mkdir(parents=True, exist_ok=True)
DBFILE = DATA / "restaurant.db"
PASSWORD = os.environ.get("ADMIN_PASSWORD", "").strip()          # mot de passe du directeur principal (utilisateur "admin")
STAFF = "/" + os.environ.get("ADMIN_PATH", "gestion").strip("/")
MANAGER = "/" + os.environ.get("MANAGER_PATH", "direction").strip("/")
TYPES = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
STATIC = {"manifest.webmanifest": "application/manifest+json", "sw.js": "text/javascript", "icon-192.png": "image/png",
          "icon-512.png": "image/png", "logo.svg": "image/svg+xml", "app.css": "text/css; charset=utf-8",
          "common.js": "text/javascript; charset=utf-8", "map.js": "text/javascript; charset=utf-8",
          "manifest.json": "application/manifest+json", "app-192.png": "image/png", "app-512.png": "image/png",
          "app-maskable-512.png": "image/png", "apple-touch-icon.png": "image/png"}
NEW, ACCEPTED, PREPARING, READY, DONE, REJECTED = "nouvelle", "acceptée", "en préparation", "prête", "terminée", "annulée"
NEXT = {NEW: (ACCEPTED, REJECTED), ACCEPTED: (PREPARING, REJECTED), PREPARING: (READY, REJECTED), READY: (DONE, REJECTED)}
# Anciennes descriptions (elles étaient écrites dans index.html) : conservées dans la base.
_r, _e, _c, _b, _h, _w = "Riz blanc, poulet crousty, ", ", oignons frits, persil", "sauce curry", "sauce blanche", ", sauce piquante", ", sauce sucrée"
OLD_DESC = [_r + x + _e for x in (_c+_h+_w, _c+_h, _c+_w, _c, _b+_w+_h, _b+_h, _b+_w, _b)]
# Les huit plats des affiches (1.jpg à 8.jpg), 850 DA chacun (prix donné par le propriétaire).
DISH_PRICE = 85000
DISHES = [("Crousty " + n, OLD_DESC[i], f"menu-{i+1}.jpg") for i, n in enumerate(
    ("Curry Mix", "Curry Spicy", "Curry Sweet", "Curry Thai", "Mix", "Spicy", "Sweet", "Classic"))]
sessions, hits = {}, {}
# Liste trouvée dans des sources publiques, NON confirmée par l'entreprise : chaque établissement est créé
# « non vérifié » et désactivé. Seules les coordonnées fournies ou calculables (Plus Codes) sont renseignées.
SEED = (  # wilaya, ville, nom, adresse, lat, lng
    ("09 Blida", "Blida", "Blida", "50 Boulevard Mohamed Boudiaf", None, None),
    ("13 Tlemcen", "Mansourah", "Tlemcen Mansourah", "Mansourah, Tlemcen", 34.888775, -1.339337),
    ("16 Alger", "Bab Ezzouar", "Bab Ezzouar", "Route de Dar El Beida", None, None),
    ("16 Alger", "Chéraga", "Chéraga", "Lot 09, N°67, Route de Ouled Fayet", None, None),
    ("16 Alger", "Dély Ibrahim", "Dély Ibrahim", "108 Bois des Cars 2", None, None),
    ("16 Alger", "Draria", "Draria", "PX7W+H4Q, Draria", 36.713963, 2.995359),
    ("16 Alger", "Draria", "El Yasmine", "Les 40 Villas El Yasmine, Draria", None, None),
    ("16 Alger", "Hydra", "Sidi Yahia", "62 Chemin de Sidi Yahia, Hydra", None, None),
    ("16 Alger", "Mohammadia", "Les Bananiers", "Les Bananiers, Mohammadia", None, None),
    ("21 Skikda", "Skikda", "Skikda", "VWM5+72H, Skikda", 36.883187, 6.907609),
    ("22 Sidi Bel Abbès", "Sidi Bel Abbès", "Sidi Bel Abbès", "6 Rue de Medine", None, None),
    ("23 Annaba", "Annaba", "Annaba", "Boulevard Rizzi Amor, local n° 2", None, None),
    ("31 Oran", "Oran", "Maraval", "Rue Hamamouche Abed, Maraval", None, None),
    ("35 Boumerdès", "Boumerdès", "Boumerdès", "Boulevard des Martyrs", None, None),
)


class Err(Exception):
    def __init__(self, code, status=400): super().__init__(code); self.code, self.status = code, status


@contextmanager
def db():
    c = sqlite3.connect(DBFILE, timeout=10); c.row_factory = sqlite3.Row
    try:
        with c: yield c
    finally: c.close()


def columns(c, table): return [r["name"] for r in c.execute(f"PRAGMA table_info({table})")]


def init():
    """Crée la base, ou migre l'ancienne base (un seul restaurant) sans rien effacer."""
    legacy = False
    if DBFILE.is_file():
        with db() as c:
            legacy = c.execute("PRAGMA user_version").fetchone()[0] < 2 and bool(
                c.execute("SELECT 1 FROM sqlite_master WHERE name='products'").fetchone())
        backup = DATA / "restaurant.db.backup-v1"
        if legacy and not backup.exists(): shutil.copy2(DBFILE, backup)
    with db() as c:
        c.execute("PRAGMA journal_mode=WAL")
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        for sql in (
            "CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, name TEXT, price INTEGER, image TEXT, available INTEGER DEFAULT 1)",
            "CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)",
            """CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT DEFAULT CURRENT_TIMESTAMP,
               name TEXT, phone TEXT, mode TEXT, address TEXT, note TEXT, items TEXT, total INTEGER, currency TEXT, status TEXT DEFAULT 'nouvelle')""",
            """CREATE TABLE IF NOT EXISTS branches(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, address TEXT DEFAULT '',
               phone TEXT DEFAULT '', whatsapp TEXT DEFAULT '', hours TEXT DEFAULT '', lat REAL, lng REAL, zones TEXT DEFAULT '[]',
               delivery_fee INTEGER, open INTEGER DEFAULT 1, delivery INTEGER DEFAULT 1, open_time TEXT DEFAULT '11:00',
               close_time TEXT DEFAULT '00:00', deleted INTEGER DEFAULT 0)""",
            """CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL,
               role TEXT NOT NULL, branch_id INTEGER, perm_products INTEGER DEFAULT 1, perm_orders INTEGER DEFAULT 1, active INTEGER DEFAULT 1)"""):
            c.execute(sql)
        added = {"branches": ("wilaya TEXT DEFAULT ''", "city TEXT DEFAULT ''", "active INTEGER DEFAULT 1", "verified INTEGER DEFAULT 1"),
                 "products": ("category TEXT DEFAULT 'plat'", "branch_id INTEGER", "description TEXT DEFAULT ''", "crop INTEGER DEFAULT 0"),
                 "orders": ("gps TEXT DEFAULT ''", "branch_id INTEGER", "code TEXT", "token TEXT", "area TEXT DEFAULT ''",
                            "fee INTEGER DEFAULT 0", "reason TEXT DEFAULT ''", "updated TEXT")}
        for table, cols in added.items():
            for col in cols:
                if col.split()[0] not in columns(c, table): c.execute(f"ALTER TABLE {table} ADD COLUMN {col}")
        c.execute("CREATE UNIQUE INDEX IF NOT EXISTS orders_code ON orders(code)")
        c.execute("CREATE INDEX IF NOT EXISTS orders_branch ON orders(branch_id, status)")
        c.execute("INSERT OR IGNORE INTO settings VALUES('currency','DA')")
        c.execute("UPDATE settings SET value='DA' WHERE key='currency' AND value='€'")
        if legacy: migrate(c)
        if not c.execute("SELECT 1 FROM settings WHERE key='branches_seeded'").fetchone():
            for row in SEED:
                if not c.execute("SELECT 1 FROM branches WHERE name=?", (row[2],)).fetchone():
                    c.execute("INSERT INTO branches(wilaya,city,name,address,lat,lng,active,verified) VALUES(?,?,?,?,?,?,0,0)", row)
            c.execute("INSERT INTO settings VALUES('branches_seeded','1')")
        for i, (_, _, image) in enumerate(DISHES, 1):
            if (ROOT/f"{i}.jpg").is_file() and not (IMG/image).is_file(): shutil.copy2(ROOT/f"{i}.jpg", IMG/image)
        if not c.execute("SELECT 1 FROM settings WHERE key='dishes_seeded'").fetchone():
            for b in c.execute("SELECT id,name FROM branches WHERE deleted=0").fetchall():
                if b["name"] in {row[2] for row in SEED} and not c.execute("SELECT 1 FROM products WHERE branch_id=?", (b["id"],)).fetchone():
                    for name, description, image in DISHES:
                        c.execute("INSERT INTO products(name,price,image,category,description,branch_id,crop) VALUES(?,?,?,'plat',?,?,1)",
                                  (name, DISH_PRICE, image, description, b["id"]))
            c.execute("INSERT INTO settings VALUES('dishes_seeded','1')")
        # Le propriétaire a ouvert les 14 établissements aux commandes et fixé le prix des huit plats.
        if not c.execute("SELECT 1 FROM settings WHERE key='branches_opened'").fetchone():
            for row in SEED: c.execute("UPDATE branches SET active=1, verified=1 WHERE name=? AND deleted=0", (row[2],))
            c.execute("UPDATE products SET price=? WHERE price IS NULL AND image LIKE 'menu-%'", (DISH_PRICE,))
            c.execute("INSERT INTO settings VALUES('branches_opened','1')")
        c.execute("PRAGMA user_version=2")


def migrate(c):
    """Toutes les données existantes deviennent celles du premier établissement."""
    s = {r["key"]: r["value"] for r in c.execute("SELECT * FROM settings")}
    try: fee = cents(s.get("delivery_fee"))
    except Err: fee = None
    bid = c.execute("""INSERT INTO branches(name,address,phone,whatsapp,hours,delivery_fee,open,delivery,open_time,close_time)
        VALUES('Thaisty Crousty',?,?,?,?,?,?,?,?,?)""", (s.get("address", ""), s.get("phone", ""), s.get("whatsapp", ""), s.get("hours", ""),
        fee, int(s.get("open", "1") == "1"), int(s.get("delivery", "1") == "1"), s.get("open_time") or "11:00", s.get("close_time") or "00:00")).lastrowid
    c.execute("UPDATE products SET branch_id=? WHERE branch_id IS NULL", (bid,))
    c.execute("UPDATE orders SET branch_id=? WHERE branch_id IS NULL", (bid,))
    for i, text in enumerate(OLD_DESC, 1):
        c.execute("UPDATE products SET description=? WHERE id=? AND coalesce(description,'')=''", (text, i))
        # Les 8 photos d'origine sont des captures d'écran : l'ancien cadrage est conservé pour elles seulement.
        row = c.execute("SELECT id,image FROM products WHERE id=?", (i,)).fetchone()
        if row and row["image"] == f"{i}.jpg" and (IMG/row["image"]).is_file() and (ROOT/row["image"]).is_file() \
                and (IMG/row["image"]).read_bytes() == (ROOT/row["image"]).read_bytes():
            c.execute("UPDATE products SET crop=1 WHERE id=?", (i,))
    for r in c.execute("SELECT id FROM orders WHERE code IS NULL").fetchall():
        c.execute("UPDATE orders SET code=? WHERE id=?", (new_code(), r["id"]))


# ---------- validation ----------
def text(d, k, maximum): 
    v = d.get(k)
    return "" if v is None else str(v).strip()[:maximum]

def integer(v):
    if isinstance(v, bool) or not re.fullmatch(r"\d{1,9}", str(v)): raise Err("invalid")
    return int(v)

def cents(v):
    if v in (None, ""): return None
    try: n = float(str(v).replace(",", "."))
    except ValueError: raise Err("bad_price")
    if not math.isfinite(n) or not 0 <= n <= 100_000: raise Err("bad_price")
    return round(n * 100)

def point(lat, lng):
    if lat in (None, "") and lng in (None, ""): return None
    try: a, b = float(lat), float(lng)
    except (TypeError, ValueError): raise Err("bad_gps")
    if not (math.isfinite(a) and math.isfinite(b) and -90 <= a <= 90 and -180 <= b <= 180): raise Err("bad_gps")
    return round(a, 6), round(b, 6)

def clean_zones(z):
    if not isinstance(z, list) or len(z) > 40: raise Err("bad_zone")
    out = []
    for item in z:
        if not isinstance(item, dict): raise Err("bad_zone")
        name, poly = text(item, "name", 60), item.get("points")
        if not name or not isinstance(poly, list) or not 3 <= len(poly) <= 200: raise Err("bad_zone")
        pts = []
        for p in poly:
            if not isinstance(p, list) or len(p) != 2 or not (q := point(*p)): raise Err("bad_zone")
            pts.append(list(q))
        out.append({"name": name, "points": pts})
    return out


# ---------- règles métier ----------
def is_open(b):
    now = datetime.now(timezone(timedelta(hours=1))).strftime("%H:%M")  # heure d'Algérie
    a, z = b["open_time"], b["close_time"]
    return bool(b["open"]) and (a == z or (a <= now < z if a < z else now >= a or now < z))

def inside(pt, poly):
    (y, x), hit = pt, False
    for i, (y1, x1) in enumerate(poly):
        y2, x2 = poly[i-1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: hit = not hit
    return hit

def public_branch(b):
    return {**{k: b[k] for k in ("id", "name", "wilaya", "city", "address", "phone", "whatsapp", "hours", "lat", "lng", "open_time", "close_time", "delivery_fee")},
            "isopen": is_open(b), "delivery": bool(b["delivery"]),
            "areas": sorted({z["name"] for z in json.loads(b["zones"])})}

def live_branches(c): return c.execute("SELECT * FROM branches WHERE deleted=0 ORDER BY wilaya, city, name, id").fetchall()
def public_branches(c): return [b for b in live_branches(c) if b["active"] and b["verified"]]

def serves(b, pt, area):
    """Sans zone définie, l'établissement livre à la position choisie par le client ; sinon ses zones s'appliquent."""
    zones = json.loads(b["zones"])
    return not zones or any(inside(pt, z["points"]) if pt else z["name"].casefold() == area.casefold() for z in zones)

def new_code():
    return "".join(secrets.choice("23456789ABCDEFGHJKMNPQRSTUVWXYZ") for _ in range(8))

def digest(t): return hashlib.sha256(t.encode()).hexdigest()

def create_order(d):
    name, phone, mode, address, area = text(d, "name", 80), text(d, "phone", 30), text(d, "mode", 20), text(d, "address", 200), text(d, "area", 60)
    if len(name) < 2 or not 6 <= len(re.sub(r"\D", "", phone)) <= 15 or not re.fullmatch(r"[\d +().-]+", phone): raise Err("bad_contact")
    if mode not in ("emporter", "livraison"): raise Err("invalid")
    pt = point(d.get("lat"), d.get("lng")) if mode == "livraison" else None
    area = area if mode == "livraison" and not pt else ""
    items = d.get("items")
    if not isinstance(items, list) or not items: raise Err("empty_cart")
    if len(items) > 60: raise Err("invalid")
    bid = integer(d.get("branch_id"))
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        b = c.execute("SELECT * FROM branches WHERE id=? AND deleted=0 AND active=1 AND verified=1", (bid,)).fetchone()
        if not b: raise Err("not_found", 404)
        fee = 0
        if mode == "livraison":
            if not pt and len(address) < 5: raise Err("address_required")
            if not b["delivery"] or not serves(b, pt, area): raise Err("no_delivery", 404)
            fee = b["delivery_fee"] or 0
        else:
            address = ""
        if not is_open(b): raise Err("closed", 409)
        lines, total, seen = [], fee, set()
        for it in items:
            if not isinstance(it, dict): raise Err("invalid")
            pid, q = integer(it.get("id")), it.get("qty")
            if type(q) is not int or not 1 <= q <= 50 or pid in seen: raise Err("bad_quantity")
            p = c.execute("SELECT * FROM products WHERE id=? AND branch_id=?", (pid, b["id"])).fetchone()
            if not p or p["price"] is None or not p["available"]: raise Err("unavailable", 409)
            seen.add(pid); total += p["price"] * q
            lines.append({"name": p["name"], "qty": q, "price": p["price"], "category": p["category"]})
        if d.get("expect") is not None and d["expect"] != total: raise Err("price_changed", 409)
        currency = c.execute("SELECT value FROM settings WHERE key='currency'").fetchone()[0]
        code, token = new_code(), secrets.token_urlsafe(24)
        oid = c.execute("""INSERT INTO orders(name,phone,mode,address,note,items,total,currency,gps,branch_id,code,token,area,fee,updated)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)""",
            (name, phone, mode, address, text(d, "note", 300), json.dumps(lines), total, currency,
             "%f,%f" % pt if pt else "", b["id"], code, digest(token), area, fee)).lastrowid
    return {"id": oid, "code": code, "token": token, "items": lines, "fee": fee, "total": total, "currency": currency,
            "branch": public_branch(b)}

def tracking(c, o):
    b = c.execute("SELECT * FROM branches WHERE id=?", (o["branch_id"],)).fetchone()
    return {**{k: o[k] for k in ("code", "created", "updated", "mode", "status", "reason", "total", "fee", "currency")},
            "items": json.loads(o["items"]), "branch": public_branch(b) if b else None}

def order_row(o):
    r = {k: o[k] for k in o.keys() if k != "token"}
    r["items"] = json.loads(r["items"]); return r

def set_status(c, order, status, reason):
    if status not in NEXT.get(order["status"], ()): raise Err("bad_transition", 409)
    if status == REJECTED and len(reason) < 3: raise Err("reason_required")
    done = c.execute("UPDATE orders SET status=?, reason=?, updated=CURRENT_TIMESTAMP WHERE id=? AND status=?",
                     (status, reason if status == REJECTED else "", order["id"], order["status"])).rowcount
    if not done: raise Err("bad_transition", 409)


# ---------- comptes ----------
def hash_password(p, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + "$" + hashlib.pbkdf2_hmac("sha256", p.encode(), bytes.fromhex(salt), 200_000).hex()

ROOT_USER = {"id": 0, "username": "admin", "role": "manager", "branch_id": None, "perm_products": 1, "perm_orders": 1, "active": 1}

def check_login(username, password):
    if username == "admin":
        return ROOT_USER if PASSWORD and hmac.compare_digest(password.encode(), PASSWORD.encode()) else None
    with db() as c: u = c.execute("SELECT * FROM users WHERE username=? AND active=1", (username,)).fetchone()
    stored = u["password"] if u else "00" * 16 + "$"
    ok = hmac.compare_digest(hash_password(password, stored.split("$")[0]), stored)
    return dict(u) if u and ok else None

def drop_sessions(uid):
    for t in [t for t, (u, _) in list(sessions.items()) if u == uid]: sessions.pop(t, None)

def limited(key, maximum, window, record=True):
    now = time.time()
    if len(hits) > 5000:
        for k in [k for k, v in list(hits.items()) if not v or now - v[-1] > 900]: hits.pop(k, None)
    recent = [t for t in hits.get(key, []) if now - t < window]
    if record: recent.append(now)
    hits[key] = recent
    return len(recent) > maximum


# ---------- actions du personnel (toujours limitées à un établissement) ----------
def staff_branch(c, user, wanted):
    """Un employé ne choisit jamais son établissement : il vient de son compte."""
    bid = user["branch_id"] if user["role"] == "worker" else wanted
    if user["role"] == "manager" and bid in (None, ""):
        first = c.execute("SELECT id FROM branches WHERE deleted=0 ORDER BY active DESC, id").fetchone()
        return first["id"] if first else None
    bid = integer(bid)
    if not c.execute("SELECT 1 FROM branches WHERE id=? AND deleted=0", (bid,)).fetchone(): raise Err("not_found", 404)
    return bid

def own(c, user, table, rid):
    row = c.execute(f"SELECT * FROM {table} WHERE id=?", (integer(rid),)).fetchone()
    if not row or (user["role"] == "worker" and row["branch_id"] != user["branch_id"]): raise Err("not_found", 404)
    return row

def need(user, perm):
    if not user[perm]: raise Err("forbidden", 403)

# Les plats sont les mêmes dans tous les établissements : seul le directeur les modifie, partout à la fois.
# Les boissons (et la disponibilité d'un plat) restent propres à chaque établissement.
def siblings(c, p):
    if p["category"] != "plat": return [p["id"]]
    return [r["id"] for r in c.execute("SELECT id FROM products WHERE category='plat' AND name=?", (p["name"],))]

def save_product(c, user, d):
    name, price = text(d, "name", 60), cents(d.get("price"))
    category = d.get("category")
    boss = user["role"] == "manager"
    if d.get("id"):
        p = own(c, user, "products", d["id"])
        new = (name or p["name"], price if "price" in d else p["price"], category if category in ("plat", "boisson") else p["category"],
               text(d, "description", 200) if "description" in d else p["description"])
        if new != (p["name"], p["price"], p["category"], p["description"]):
            if not boss and "plat" in (p["category"], new[2]): raise Err("shared_dish", 403)
            for pid in siblings(c, p): c.execute("UPDATE products SET name=?, price=?, category=?, description=? WHERE id=?", (*new, pid))
        if "available" in d: c.execute("UPDATE products SET available=? WHERE id=?", (int(bool(d["available"])), p["id"]))
        return {"id": p["id"]}
    bid = staff_branch(c, user, d.get("branch_id"))
    if not name or price is None or category not in ("plat", "boisson") or not bid: raise Err("name_price_required")
    if category == "plat" and not boss: raise Err("shared_dish", 403)
    add = lambda b: c.execute("INSERT INTO products(name,price,category,description,branch_id) VALUES(?,?,?,?,?)",
                              (name, price, category, text(d, "description", 200), b)).lastrowid
    if category == "boisson": return {"id": add(bid)}
    if c.execute("SELECT 1 FROM products WHERE category='plat' AND name=?", (name,)).fetchone(): raise Err("dish_exists", 409)
    ids = {b["id"]: add(b["id"]) for b in live_branches(c)}
    return {"id": ids[bid]}

def remove_image(name):
    with db() as c:   # une photo de plat sert à plusieurs établissements
        if c.execute("SELECT 1 FROM products WHERE image=?", (name,)).fetchone(): return
    if name and not name.startswith("menu-") and re.fullmatch(r"[\w-]+\.(jpg|png|webp)", name): (IMG / name).unlink(missing_ok=True)   # menu-* : photos partagées

def save_branch(c, d):
    name = text(d, "name", 60)
    if not name: raise Err("name_required")
    for k in ("open_time", "close_time"):
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(d.get(k, ""))): raise Err("bad_time")
    pt = point(d.get("lat"), d.get("lng")) or (None, None)
    values = (name, text(d, "address", 200), text(d, "phone", 30), text(d, "whatsapp", 30), text(d, "hours", 100), *pt,
              json.dumps(clean_zones(d.get("zones", []))), cents(d.get("delivery_fee")), int(bool(d.get("open"))),
              int(bool(d.get("delivery"))), d["open_time"], d["close_time"],
              text(d, "wilaya", 60), text(d, "city", 60), int(bool(d.get("active", True))), int(bool(d.get("verified", True))))
    if values[-2] and not values[-1]: raise Err("verify_first")
    cols = "name,address,phone,whatsapp,hours,lat,lng,zones,delivery_fee,open,delivery,open_time,close_time,wilaya,city,active,verified".split(",")
    if d.get("id"):
        if not c.execute(f"UPDATE branches SET {','.join(k+'=?' for k in cols)} WHERE id=? AND deleted=0",
                         (*values, integer(d["id"]))).rowcount: raise Err("not_found", 404)
        return {"id": integer(d["id"])}
    new = c.execute(f"INSERT INTO branches({','.join(cols)}) VALUES({','.join('?'*len(cols))})", values).lastrowid
    c.execute("""INSERT INTO products(name,price,image,category,description,crop,branch_id)
        SELECT p.name,p.price,p.image,p.category,p.description,p.crop,? FROM products p JOIN branches b ON b.id=p.branch_id
        WHERE p.category='plat' AND b.deleted=0 GROUP BY p.name ORDER BY min(p.id)""", (new,))
    return {"id": new}

def delete_branch(c, d):
    bid = integer(d.get("id"))
    if c.execute("SELECT 1 FROM orders WHERE branch_id=? AND status NOT IN (?,?)", (bid, DONE, REJECTED)).fetchone():
        raise Err("branch_has_orders", 409)
    # Suppression logique : l'historique des ventes reste consultable.
    if not c.execute("UPDATE branches SET deleted=1 WHERE id=? AND deleted=0", (bid,)).rowcount: raise Err("not_found", 404)
    for u in c.execute("SELECT id FROM users WHERE branch_id=? AND role='worker'", (bid,)).fetchall():
        c.execute("UPDATE users SET active=0 WHERE id=?", (u["id"],)); drop_sessions(u["id"])

def save_user(c, d):
    username, password, role = text(d, "username", 30).lower(), str(d.get("password") or "").strip(), d.get("role")
    uid = integer(d["id"]) if d.get("id") else None
    if role not in ("worker", "manager"): raise Err("invalid")
    if not re.fullmatch(r"[a-z0-9._-]{3,30}", username) or username == "admin": raise Err("bad_username")
    if (password or not uid) and not 8 <= len(password) <= 100: raise Err("weak_password")
    bid = None
    if role == "worker":
        bid = integer(d.get("branch_id"))
        if not c.execute("SELECT 1 FROM branches WHERE id=? AND deleted=0", (bid,)).fetchone(): raise Err("not_found", 404)
    values = [username, role, bid, int(bool(d.get("perm_products"))), int(bool(d.get("perm_orders"))), int(bool(d.get("active", True)))]
    try:
        if uid:
            if not c.execute("UPDATE users SET username=?,role=?,branch_id=?,perm_products=?,perm_orders=?,active=? WHERE id=?",
                             (*values, uid)).rowcount: raise Err("not_found", 404)
            if password: c.execute("UPDATE users SET password=? WHERE id=?", (hash_password(password), uid))
            drop_sessions(uid)
        else:
            c.execute("INSERT INTO users(username,role,branch_id,perm_products,perm_orders,active,password) VALUES(?,?,?,?,?,?,?)",
                      (*values, hash_password(password)))
    except sqlite3.IntegrityError: raise Err("username_taken", 409)

def staff_view(c, user, wanted):
    bid = staff_branch(c, user, wanted)
    out = {"user": {k: user[k] for k in ("username", "role", "perm_products", "perm_orders")}, "branch": None, "products": [], "orders": [],
           "branches": [{"id": b["id"], "name": b["name"]} for b in live_branches(c)] if user["role"] == "manager" else []}
    if not bid: return out
    out["branch"] = public_branch(c.execute("SELECT * FROM branches WHERE id=?", (bid,)).fetchone())
    out["branch"]["open_switch"] = bool(c.execute("SELECT open FROM branches WHERE id=?", (bid,)).fetchone()["open"])
    out["products"] = [dict(r) for r in c.execute("SELECT * FROM products WHERE branch_id=? ORDER BY id", (bid,))]
    if user["perm_orders"]:
        rows = c.execute("SELECT * FROM orders WHERE branch_id=? AND status NOT IN (?,?) ORDER BY id DESC", (bid, DONE, REJECTED)).fetchall()
        rows += c.execute("SELECT * FROM orders WHERE branch_id=? AND status IN (?,?) ORDER BY id DESC LIMIT 100", (bid, DONE, REJECTED)).fetchall()
        out["orders"] = [order_row(r) for r in rows]
    return out

def manager_view(c, query):
    days = {"today": 0, "7": 6, "30": 29}.get(query.get("period"))
    since = "0000"
    if days is not None:
        midnight = datetime.now(timezone(timedelta(hours=1))).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days)
        since = midnight.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    stats = [dict(r) for r in c.execute("""SELECT b.id, b.name, b.deleted, count(o.id) AS orders,
        coalesce(sum(o.status=?),0) AS delivered, coalesce(sum(o.status=?),0) AS rejected,
        coalesce(sum(CASE WHEN o.status=? THEN o.total END),0) AS revenue,
        count(DISTINCT o.phone) AS customers
        FROM branches b LEFT JOIN orders o ON o.branch_id=b.id AND o.created>=?
        GROUP BY b.id HAVING (b.deleted=0 AND b.active=1) OR count(o.id)>0 ORDER BY revenue DESC, b.id""", (DONE, REJECTED, DONE, since))]
    where, args = ["created>=?"], [since]
    if query.get("branch"): where.append("branch_id=?"); args.append(integer(query["branch"]))
    orders = [order_row(r) for r in c.execute(f"SELECT * FROM orders WHERE {' AND '.join(where)} ORDER BY id DESC LIMIT 200", args)]
    branches = [{**dict(b), "zones": json.loads(b["zones"])} for b in live_branches(c)]
    users = [dict(r) for r in c.execute("SELECT id,username,role,branch_id,perm_products,perm_orders,active FROM users ORDER BY id")]
    currency = c.execute("SELECT value FROM settings WHERE key='currency'").fetchone()[0]
    return {"branches": branches, "users": users, "stats": stats, "orders": orders, "currency": currency}


class H(BaseHTTPRequestHandler):
    timeout = 30

    def send(self, code, body, ctype="application/json", headers=(), cache="no-store"):
        if not isinstance(body, bytes): body = json.dumps(body).encode()
        self.send_response(code)
        for k, v in [("Content-Type", ctype), ("Content-Length", len(body)), ("X-Content-Type-Options", "nosniff"),
                     ("X-Frame-Options", "DENY"), ("Cache-Control", cache), *headers]: self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)

    def page(self, f, t="text/html; charset=utf-8"): self.send(200, (ROOT/f).read_bytes(), t)

    def sid(self):
        m = re.search(r"(?:^|; )sid=([\w-]+)", self.headers.get("Cookie", ""))
        return m[1] if m else ""

    def user(self, role=None):
        """Le compte est relu dans la base à chaque requête : un compte désactivé est coupé immédiatement."""
        uid, until = sessions.get(self.sid(), (None, 0))
        u = None
        if until > time.time():
            if uid == 0: u = ROOT_USER
            else:
                with db() as c: row = c.execute("SELECT * FROM users WHERE id=? AND active=1", (uid,)).fetchone()
                u = dict(row) if row else None
        if not u: raise Err("login_required", 401)
        if role and u["role"] != role: raise Err("forbidden", 403)
        return u

    def raw(self, maximum):
        n = int(self.headers.get("Content-Length") or 0)
        if not 0 <= n <= maximum: raise Err("too_large", 413)
        return self.rfile.read(n)

    def json(self, maximum=20_000):
        if "application/json" not in self.headers.get("Content-Type", ""): raise Err("invalid")
        d = json.loads(self.raw(maximum))
        if not isinstance(d, dict): raise Err("invalid")
        return d

    def ip(self):
        chain = self.headers.get("X-Forwarded-For", self.client_address[0]).split(",")
        if os.environ.get("RENDER"):   # Render place le visiteur en premier ; derrière, ses propres relais
            return (self.headers.get("CF-Connecting-IP") or chain[0]).strip()
        return chain[-1].strip()

    def handle_errors(self, fn):
        try: fn()
        except Err as e: self.send(e.status, {"error": e.code})
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError): self.send(400, {"error": "invalid"})

    def do_GET(self): self.handle_errors(self.get)
    def do_POST(self): self.handle_errors(self.post)

    def get(self):
        p, _, qs = self.path.partition("?")
        query = {k: v[0] for k, v in parse_qs(qs).items()}
        if p == "/": return self.send(200, (ROOT/"index.html").read_bytes().replace(b"STAFFURL", STAFF.encode()), "text/html; charset=utf-8")
        if p == STAFF: return self.page("admin.html")
        if p == MANAGER: return self.send(200, (ROOT/"manager.html").read_bytes().replace(b"STAFFURL", STAFF.encode()), "text/html; charset=utf-8")
        if p[1:] in STATIC: return self.page(p[1:], STATIC[p[1:]])
        if p == "/robots.txt": return self.send(200, b"User-agent: *\nDisallow: /api/\n", "text/plain")
        m = re.fullmatch(r"/images/([\w-]+\.(jpg|png|webp))", p)
        if m and (IMG/m[1]).is_file(): return self.send(200, (IMG/m[1]).read_bytes(), TYPES[m[2]], cache="public, max-age=86400")
        if p == "/api/staff-branches":   # noms et adresses seulement : ne donne aucun accès
            with db() as c:
                keys = ("id", "name", "wilaya", "city", "address", "lat", "lng", "verified")
                return self.send(200, {"branches": [{k: b[k] for k in keys} for b in live_branches(c)]})
        if p == "/api/catalog":
            with db() as c:
                products = [dict(r) for r in c.execute("""SELECT p.id,p.branch_id,p.name,p.price,p.image,p.available,p.category,p.description,p.crop
                    FROM products p JOIN branches b ON b.id=p.branch_id WHERE b.deleted=0 AND b.active=1 AND b.verified=1 ORDER BY p.id""")]
                if not products:   # aucun établissement actif : la carte reste visible, sans prix ni commande
                    products = [{"id": None, "branch_id": None, "name": n, "price": None, "image": image, "available": 1,
                                 "category": "plat", "description": d, "crop": 1} for n, d, image in DISHES]
                return self.send(200, {"products": products})
        if p == "/api/config":
            with db() as c:
                rows = public_branches(c)
                areas = sorted({z["name"] for b in rows if b["delivery"] for z in json.loads(b["zones"])})
                currency = c.execute("SELECT value FROM settings WHERE key='currency'").fetchone()[0]
                return self.send(200, {"branches": [public_branch(b) for b in rows], "areas": areas, "currency": currency})
        if p == "/api/menu":
            with db() as c:
                b = c.execute("SELECT * FROM branches WHERE id=? AND deleted=0 AND active=1 AND verified=1", (integer(query.get("branch")),)).fetchone()
                if not b: raise Err("not_found", 404)
                products = [dict(r) for r in c.execute(
                    "SELECT id,name,price,image,available,category,description,crop FROM products WHERE branch_id=? ORDER BY id", (b["id"],))]
                return self.send(200, {"branch": public_branch(b), "products": products})
        if p == "/api/staff":
            u = self.user()
            with db() as c: return self.send(200, staff_view(c, u, query.get("branch")))
        if p == "/api/manager":
            self.user("manager")
            with db() as c: return self.send(200, manager_view(c, query))
        self.send(404, {"error": "not_found"})

    def post(self):
        p = self.path.split("?")[0]
        ip = self.ip()
        if p == "/api/orders":
            if limited("o"+ip, 30, 600): raise Err("too_many", 429)
            return self.send(201, create_order(self.json()))
        if p == "/api/track":
            # Seuls les échecs sont comptés. Un jeton secret valide passe toujours (IP partagées sur mobile).
            d = self.json()
            code, token, phone = text(d, "code", 12).upper(), text(d, "token", 64), re.sub(r"\D", "", text(d, "phone", 30))
            with db() as c:
                o = c.execute("SELECT * FROM orders WHERE code=?", (code,)).fetchone()
                stored = re.sub(r"\D", "", o["phone"]) if o else ""
                by_token = bool(o and token and o["token"] and hmac.compare_digest(digest(token), o["token"]))
                if not by_token and limited("t"+ip, 30, 600, record=False): raise Err("too_many", 429)
                by_phone = bool(o and len(phone) >= 6 and hmac.compare_digest(phone[-9:], stored[-9:]))
                if not (by_token or by_phone):
                    limited("t"+ip, 30, 600); raise Err("order_not_found", 404)
                return self.send(200, tracking(c, o))
        if p == "/api/login":
            d = self.json()
            username = text(d, "username", 30).lower() or "admin"
            # Seuls les échecs comptent, et un essai bloqué ne prolonge pas le blocage.
            if limited("l"+ip, 9, 600, record=False) or limited("u"+username+ip, 5, 600, record=False): raise Err("too_many", 429)
            u = check_login(username, str(d.get("password", "")).strip()[:200])
            # Choisir un établissement ne donne aucun droit : le compte doit y être rattaché.
            if not u or (u["role"] == "worker" and str(d.get("branch_id")) != str(u["branch_id"])):
                limited("l"+ip, 9, 600); limited("u"+username+ip, 5, 600)
                with db() as c: known = username == "admin" or bool(c.execute("SELECT 1 FROM users WHERE username=? AND active=1", (username,)).fetchone())
                # Diagnostic sans aucun secret : ni le nom saisi ni le mot de passe ne sont écrits.
                why = "compte inexistant" if not known else "mot de passe incorrect" if not u else "autre établissement choisi"
                print(f"connexion refusée ({'directeur' if username == 'admin' else 'employé'}) : {why}", flush=True)
                raise Err("bad_login", 401)
            t = secrets.token_urlsafe(32); sessions[t] = (u["id"], time.time() + 43200)
            return self.send(200, {"role": u["role"]}, headers=[("Set-Cookie", self.cookie(t, 43200))])
        if p == "/api/logout":
            self.json(); sessions.pop(self.sid(), None)
            return self.send(200, {}, headers=[("Set-Cookie", self.cookie("", 0))])

        m = re.fullmatch(r"/api/image/(\d{1,9})", p)
        if m:
            u = self.user(); need(u, "perm_products")
            if not self.headers.get("Content-Type", "").startswith("image/"): raise Err("bad_image")
            with db() as c:   # vérifié avant de lire le fichier
                if own(c, u, "products", m[1])["category"] == "plat" and u["role"] != "manager": raise Err("shared_dish", 403)
            b = self.raw(8_000_000)
            ext = "jpg" if b[:3] == b"\xff\xd8\xff" else "png" if b[:8] == b"\x89PNG\r\n\x1a\n" else "webp" if b[:4] == b"RIFF" and b[8:12] == b"WEBP" else None
            if not ext: raise Err("bad_image")
            name = f"{m[1]}-{secrets.token_hex(6)}.{ext}"; (IMG/name).write_bytes(b)
            with db() as c:
                row = own(c, u, "products", m[1]); old = row["image"]
                for pid in siblings(c, row): c.execute("UPDATE products SET image=?, crop=0 WHERE id=?", (name, pid))
            remove_image(old)
            return self.send(200, {"image": name})

        if p.startswith("/api/manager/"):
            self.user("manager")
            d = self.json(400_000)
            action = {"/api/manager/branch": save_branch, "/api/manager/branch-delete": delete_branch, "/api/manager/user": save_user}.get(p)
            if not action: raise Err("not_found", 404)
            with db() as c: out = action(c, d) or {}
            return self.send(200, out)   # réponse envoyée seulement après l'enregistrement

        u = self.user()
        d = self.json()
        old_image = None
        with db() as c:
            if p == "/api/product":
                need(u, "perm_products"); out = save_product(c, u, d)
            elif p == "/api/delete":
                need(u, "perm_products"); row = own(c, u, "products", d.get("id"))
                if row["category"] == "plat" and u["role"] != "manager": raise Err("shared_dish", 403)
                for pid in siblings(c, row): c.execute("DELETE FROM products WHERE id=?", (pid,))
                old_image = row["image"]; out = {}
            elif p == "/api/status":
                need(u, "perm_orders"); set_status(c, own(c, u, "orders", d.get("id")), d.get("status"), text(d, "reason", 200)); out = {}
            elif p == "/api/switch":
                need(u, "perm_orders"); bid = staff_branch(c, u, d.get("branch_id"))
                for k in ("open", "delivery"):
                    if k in d: c.execute(f"UPDATE branches SET {k}=? WHERE id=?", (int(bool(d[k])), bid))
                out = {}
            else: raise Err("not_found", 404)
        remove_image(old_image)
        self.send(200, out)

    def cookie(self, value, age):
        secure = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
        return f"sid={value}; HttpOnly; SameSite=Strict; Path=/; Max-Age={age}{secure}"


if __name__ == "__main__":
    if len(PASSWORD) < 10: raise SystemExit("Définissez ADMIN_PASSWORD (10 caractères minimum).")
    init(); port = int(os.environ.get("PORT", 8000))
    print(f"Site : http://localhost:{port}   Employés : http://localhost:{port}{STAFF}   Direction : http://localhost:{port}{MANAGER}")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
