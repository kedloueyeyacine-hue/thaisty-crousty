"""اختبارات آلية: python3 test.py  (لا تحتاج أي مكتبة)"""
import os, sys, json, time, sqlite3, subprocess, tempfile, threading, urllib.request as u, urllib.error
from pathlib import Path
ROOT = Path(__file__).parent; BASE = "http://127.0.0.1:8765"; count = 0
def start(data):
    env = dict(os.environ, DATA_DIR=data, PORT="8765", ADMIN_PASSWORD="test-password-123")
    p = subprocess.Popen([sys.executable, str(ROOT/"server.py")], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):
        try: u.urlopen(BASE+"/api/config"); return p
        except Exception: time.sleep(.1)
    raise SystemExit("le serveur ne démarre pas")
class Who:
    n = 0
    def __init__(self): Who.n += 1; self.cookie, self.ip = "", f"10.0.0.{Who.n}"
    def call(self, path, data=None, ctype="application/json"):
        body = data if isinstance(data, bytes) or data is None else json.dumps(data).encode()
        try: r = u.urlopen(u.Request(BASE+path, body, {"Content-Type": ctype, "Cookie": self.cookie, "X-Forwarded-For": self.ip}))
        except urllib.error.HTTPError as e: r = e
        if r.headers.get("Set-Cookie"): self.cookie = r.headers["Set-Cookie"].split(";")[0]
        raw = r.read()
        return r.status, json.loads(raw) if r.headers["Content-Type"] == "application/json" else raw
    def login(self, name, pw, branch=None): return self.call("/api/login", {"username": name, "password": pw, "branch_id": branch})[0]
def check(name, ok):
    global count; count += 1; print("OK  " if ok else "FAIL", name); assert ok, name

def square(lat, lng, d=.02): return [[lat-d, lng-d], [lat-d, lng+d], [lat+d, lng+d], [lat+d, lng-d]]
def branch(name, lat, lng, zone, **kw):
    return dict({"name": name, "lat": lat, "lng": lng, "zones": [{"name": zone, "points": square(lat, lng)}], "delivery_fee": "100",
                 "open": True, "delivery": True, "open_time": "00:00", "close_time": "00:00"}, **kw)

data = tempfile.mkdtemp(); srv = start(data)
try:
    boss, anon = Who(), Who()
    for p in ("/", "/gestion", "/direction", "/app.css", "/common.js", "/map.js", "/logo.svg", "/manifest.webmanifest", "/sw.js", "/icon-192.png", "/icon-512.png", "/robots.txt"):
        check("page " + p, anon.call(p)[0] == 200)
    home = anon.call("/")[1].decode()
    check("application installable, bouton masqué par défaut", 'rel="manifest" href="/manifest.json"' in home and '<button id="install" hidden>' in home and "/gestion" in home)
    check("nouvelle base vide (aucun produit ni établissement)", anon.call("/api/config")[1]["branches"] == [])
    seeded = anon.call("/api/staff-branches")[1]["branches"]
    check("14 établissements pré-remplis, aucun confirmé", len(seeded) == 14 and not any(b["verified"] for b in seeded))
    check("seules 3 positions connues", sorted(b["name"] for b in seeded if b["lat"] is not None) == ["Draria", "Skikda", "Tlemcen Mansourah"])
    check("non vérifiés invisibles pour le client", anon.call(f"/api/menu?branch={seeded[0]['id']}")[0] == 404)
    for p in ("/manifest.json", "/app-192.png", "/app-512.png", "/app-maskable-512.png", "/apple-touch-icon.png"): check("page " + p, anon.call(p)[0] == 200)
    for p in ("/api/staff", "/api/manager"): check("protégé " + p, anon.call(p)[0] == 401)
    check("écriture anonyme refusée", anon.call("/api/product", {"name": "x"})[0] == 401 and anon.call("/api/manager/branch", {})[0] == 401)
    check("mauvais mot de passe", anon.login("admin", "x") == 401)
    typo = Who()
    check("blocage après 6 échecs", [typo.login("admin", "faux") for _ in range(7)] == [401]*6 + [429])
    often = Who()
    check("les connexions réussies ne bloquent jamais", all(often.login("admin", "test-password-123") == 200 for _ in range(15)))
    check("connexion directeur", boss.login("admin", "test-password-123") == 200)
    A = boss.call("/api/manager/branch", branch("Alger", 36.75, 3.05, "Centre"))[1]["id"]
    B = boss.call("/api/manager/branch", branch("Oran", 35.70, -0.63, "Es Senia"))[1]["id"]
    check("deux établissements créés", A != B)
    check("zone invalide refusée", boss.call("/api/manager/branch", branch("x", 1, 1, "z", zones=[{"name": "z", "points": [[1, 1]]}]))[0] == 400)
    for name, b in (("ali", A), ("omar", B)):
        check("compte " + name, boss.call("/api/manager/user", {"username": name, "password": "motdepasse1", "role": "worker", "branch_id": b, "perm_products": True, "perm_orders": True, "active": True})[0] == 200)
    ali, omar = Who(), Who()
    check("bon code mais autre établissement refusé", ali.login("ali", "motdepasse1", B) == 401 and ali.login("ali", "motdepasse1") == 401 and ali.call("/api/staff")[0] == 401)
    check("mauvais code refusé", Who().login("ali", "faux-code-1", A) == 401)
    check("connexion employés", ali.login("ali", "motdepasse1", A) == 200 and omar.login("omar", "motdepasse1", B) == 200)
    check("activation impossible sans vérification", boss.call("/api/manager/branch", branch("x", 1, 1, "z", active=True, verified=False))[1]["error"] == "verify_first")
    check("employé interdit de direction", ali.call("/api/manager")[0] == 403 and ali.call("/api/manager/user", {"username": "zzz"})[0] == 403 and ali.call("/api/manager/branch", branch("pirate", 1, 1, "z"))[0] == 403)

    pa = ali.call("/api/product", {"name": "Plat A", "price": "850", "category": "plat", "branch_id": B})[1]["id"]
    ja = ali.call("/api/product", {"name": "Jus A", "price": "200", "category": "boisson"})[1]["id"]
    pb = omar.call("/api/product", {"name": "Plat B", "price": "900", "category": "plat"})[1]["id"]
    menu = lambda b: anon.call(f"/api/menu?branch={b}")[1]["products"]
    check("l'employé ne peut pas choisir un autre établissement", [p["name"] for p in menu(A)] == ["Plat A", "Jus A"] and [p["name"] for p in menu(B)] == ["Plat B"])
    check("catégories séparées", [p["category"] for p in menu(A)] == ["plat", "boisson"])
    for path, body in (("/api/product", {"id": pb, "price": "1"}), ("/api/delete", {"id": pb})):
        check("ali ne touche pas aux articles d'Oran " + path, ali.call(path, body)[0] == 404)
    png = b"\x89PNG\r\n\x1a\n" + os.urandom(64)
    check("photo d'un autre établissement refusée", ali.call(f"/api/image/{pb}", png, "image/png")[0] == 404)
    r = ali.call(f"/api/image/{pa}", png, "image/png"); first = r[1]["image"]
    check("photo envoyée et identique", r[0] == 200 and anon.call("/images/" + first)[1] == png)
    second = ali.call(f"/api/image/{pa}", png, "image/png")[1]["image"]
    check("photo remplacée, ancienne supprimée", second != first and anon.call("/images/" + first)[0] == 404)
    check("faux fichier refusé", ali.call(f"/api/image/{pa}", b"bonjour", "image/png")[0] == 400)
    check("prix négatif ou infini refusé", all(ali.call("/api/product", {"id": pa, "price": x})[0] == 400 for x in ("-1", "inf", "nan", "abc")))

    L = anon.call("/api/locate", {"lat": 36.751, "lng": 3.051})
    check("GPS Alger → Alger", L[0] == 200 and L[1]["branch"]["id"] == A)
    check("GPS Oran → Oran", anon.call("/api/locate", {"lat": 35.701, "lng": -0.631})[1]["branch"]["id"] == B)
    r = anon.call("/api/locate", {"lat": 36.80, "lng": 3.05}); check("proche mais hors zone → pas de livraison", r == (404, {"error": "no_delivery"}))
    check("sans GPS : quartier desservi", anon.call("/api/locate", {"area": "es senia"})[1]["branch"]["id"] == B)
    check("sans GPS : quartier non desservi", anon.call("/api/locate", {"area": "Inconnu"})[0] == 404)
    C = boss.call("/api/manager/branch", branch("Alger 2", 36.76, 3.06, "Centre", zones=[{"name": "Large", "points": square(36.75, 3.05, .1)}]))[1]["id"]
    near = lambda: anon.call("/api/locate", {"lat": 36.761, "lng": 3.061})[1]["branch"]["id"]
    check("sans article disponible, ignoré", near() == A)
    boss.call("/api/product", {"name": "Plat C", "price": "800", "category": "plat", "branch_id": C})
    check("deux zones couvrent → le plus proche", near() == C)
    ck = Who(); ck.login("admin", "test-password-123"); ck.call("/api/switch", {"branch_id": C, "open": False})
    check("le plus proche fermé → l'autre qui couvre", near() == A)

    base = {"name": "Client Test", "phone": "0555 12 34 56", "mode": "livraison", "branch_id": A, "lat": 36.751, "lng": 3.051, "items": [{"id": pa, "qty": 2}, {"id": ja, "qty": 1}]}
    def order(**kw): return Who().call("/api/orders", dict(base, **kw))
    check("mauvais établissement refusé", order(branch_id=B, items=[{"id": pb, "qty": 1}])[1]["error"] == "branch_changed")
    check("article d'un autre établissement refusé", order(items=[{"id": pb, "qty": 1}])[0] == 409)
    check("quantités invalides", all(order(items=[{"id": pa, "qty": q}])[0] == 400 for q in (0, -1, 51, 1.5, "2", True)))
    check("hors zone refusé à la commande", order(lat=36.9)[1]["error"] == "no_delivery")
    check("prix attendu différent", order(expect=1)[1]["error"] == "price_changed")
    r = order(total=1); o = r[1]
    check("total calculé par le serveur (2×850+200+100)", r[0] == 201 and o["total"] == 200000)
    r = Who().call("/api/orders", {"name": "Retrait", "phone": "0666000000", "mode": "emporter", "branch_id": B, "items": [{"id": pb, "qty": 1}]})
    check("retrait dans l'établissement choisi, sans frais", r[0] == 201 and r[1]["total"] == 90000)
    o2 = r[1]
    r = order(lat=None, lng=None, area="Centre", address="Rue 1, bâtiment 2")
    check("commande avec adresse manuelle", r[0] == 201)
    check("adresse obligatoire sans GPS", order(lat=None, lng=None, area="Centre")[1]["error"] == "address_required")

    va, vb = ali.call(f"/api/staff?branch={B}")[1], omar.call("/api/staff")[1]
    check("chaque employé ne voit que ses commandes", {x["branch_id"] for x in va["orders"]} == {A} and {x["branch_id"] for x in vb["orders"]} == {B} and "token" not in va["orders"][0])
    oid = o["id"]
    check("ali voit la position GPS", next(x for x in va["orders"] if x["id"] == oid)["gps"] == "36.751000,3.051000")
    check("omar ne peut pas changer la commande d'Alger", omar.call("/api/status", {"id": oid, "status": "acceptée"})[0] == 404)
    track = lambda **kw: Who().call("/api/track", dict({"code": o["code"]}, **kw))
    check("suivi par jeton", track(token=o["token"])[1]["status"] == "nouvelle")
    check("suivi par téléphone", track(phone="0555123456")[0] == 200 and track(phone="+213 555 12 34 56")[0] == 200)
    check("suivi refusé sans preuve", all(track(**k)[0] == 404 for k in ({}, {"token": o2["token"]}, {"phone": "0666000000"}, {"phone": "123456"})))
    check("le suivi n'expose pas nom/adresse/téléphone", not {"name", "phone", "address", "gps"} & set(track(token=o["token"])[1]))
    check("saut d'étape refusé", ali.call("/api/status", {"id": oid, "status": "terminée"})[0] == 409)
    for s in ("acceptée", "en préparation", "prête", "terminée"):
        check("statut " + s, ali.call("/api/status", {"id": oid, "status": s})[0] == 200 and track(token=o["token"])[1]["status"] == s)
    check("commande terminée figée", ali.call("/api/status", {"id": oid, "status": "annulée", "reason": "test"})[0] == 409)
    check("refus sans motif impossible", omar.call("/api/status", {"id": o2["id"], "status": "annulée"})[0] == 400)
    omar.call("/api/status", {"id": o2["id"], "status": "annulée", "reason": "Rupture"})
    check("motif visible par le client", Who().call("/api/track", {"code": o2["code"], "token": o2["token"]})[1]["reason"] == "Rupture")
    ali.call("/api/product", {"id": ja, "available": False})
    check("article épuisé refusé", order()[1]["error"] == "unavailable")
    ali.call("/api/switch", {"open": False})
    check("établissement fermé", order(items=[{"id": pa, "qty": 1}])[0] in (404, 409))
    ali.call("/api/switch", {"open": True})
    one = next(b for b in boss.call("/api/manager")[1]["branches"] if b["id"] == C)
    one.update(delivery_fee="100", active=False, open=True); boss.call("/api/manager/branch", one)
    check("établissement désactivé invisible", all(b["id"] != C for b in anon.call("/api/config")[1]["branches"]))
    check("catalogue public sans l'établissement désactivé", {p["branch_id"] for p in anon.call("/api/catalog")[1]["products"]} == {A, B})

    m = boss.call("/api/manager?period=today")[1]; st = {s["id"]: s for s in m["stats"]}
    check("statistiques par établissement", st[A]["revenue"] == 200000 and st[A]["orders"] == 2 and st[B]["rejected"] == 1 and st[B]["revenue"] == 0)
    check("filtre des commandes par établissement", {x["branch_id"] for x in boss.call(f"/api/manager?branch={B}")[1]["orders"]} == {B})
    uid = next(x["id"] for x in m["users"] if x["username"] == "ali")
    edit = {"id": uid, "username": "ali", "role": "worker", "branch_id": A, "perm_products": False, "perm_orders": True, "active": True}
    boss.call("/api/manager/user", edit)
    check("session coupée après modification", ali.call("/api/staff")[0] == 401)
    ali.login("ali", "motdepasse1", A)
    check("droit produits retiré", ali.call("/api/product", {"id": pa, "price": "1"})[0] == 403 and ali.call("/api/delete", {"id": pa})[0] == 403)
    boss.call("/api/manager/user", dict(edit, active=False))
    check("compte désactivé", ali.login("ali", "motdepasse1", A) == 401)
    check("suppression refusée avec commandes en cours", boss.call("/api/manager/branch-delete", {"id": A})[1]["error"] == "branch_has_orders")
    check("suppression d'établissement", boss.call("/api/manager/branch-delete", {"id": B})[0] == 200 and omar.call("/api/staff")[0] == 401
          and anon.call(f"/api/menu?branch={B}")[0] == 404 and any(s["id"] == B for s in boss.call("/api/manager")[1]["stats"]))
    check("suppression d'article", boss.call("/api/delete", {"id": ja})[0] == 200 and len(menu(A)) == 1)
    spam = Who(); check("limite de débit du suivi", [spam.call("/api/track", {"code": "X", "phone": "000000"})[0] for _ in range(40)][-1] == 429)
    spam_ok = spam.call("/api/track", {"code": o["code"], "token": o["token"]})[0]
    check("le client avec son jeton n'est pas bloqué", spam_ok == 200)
    boss.call("/api/logout", {}); check("déconnexion", boss.call("/api/manager")[0] == 401)
    srv.terminate(); srv.wait(); srv = start(data)
    check("données conservées après redémarrage", len(menu(A)) == 1 and anon.call("/images/" + second)[1] == png)
finally: srv.terminate(); srv.wait()

# ---------- migration de l'ancienne base (un seul restaurant) ----------
data = tempfile.mkdtemp(); img = Path(data)/"images"; img.mkdir()
old = sqlite3.connect(Path(data)/"restaurant.db")
old.executescript("""CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT, price INTEGER, image TEXT, available INTEGER DEFAULT 1, category TEXT DEFAULT 'plat');
CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE orders(id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT DEFAULT CURRENT_TIMESTAMP, name TEXT, phone TEXT, mode TEXT, address TEXT, note TEXT, items TEXT, total INTEGER, currency TEXT, status TEXT DEFAULT 'nouvelle', gps TEXT DEFAULT '');
INSERT INTO settings VALUES('phone','0550000000'),('delivery_fee','150'),('open','1'),('delivery','1'),('open_time','00:00'),('close_time','00:00'),('currency','DA');
INSERT INTO orders(name,phone,mode,items,total,currency,status) VALUES('Ancien','0550000001','emporter','[]',85000,'DA','terminée');""")
for i in range(1, 9):
    old.execute("INSERT INTO products(id,name,price,image) VALUES(?,?,85000,?)", (i, f"Plat {i}", f"{i}.jpg"))
    (img/f"{i}.jpg").write_bytes((ROOT/f"{i}.jpg").read_bytes())
old.commit(); old.close()
srv = start(data)
try:
    boss = Who(); boss.login("admin", "test-password-123")
    cfg = Who().call("/api/config")[1]["branches"]
    check("migration : un établissement avec les anciens réglages", len(cfg) == 1 and cfg[0]["phone"] == "0550000000" and cfg[0]["delivery_fee"] == 15000)
    items = Who().call(f"/api/menu?branch={cfg[0]['id']}")[1]["products"]
    check("migration : 8 plats, prix, photos, descriptions", len(items) == 8 and all(p["price"] == 85000 and p["crop"] and p["description"] for p in items))
    m = boss.call("/api/manager")[1]
    check("migration : historique conservé", m["orders"][0]["name"] == "Ancien" and m["stats"][0]["revenue"] == 85000)
    check("migration : sauvegarde créée", (Path(data)/"restaurant.db.backup-v1").is_file())
    srv.terminate(); srv.wait(); srv = start(data)
    check("redémarrage : pas de double migration", len(Who().call("/api/config")[1]["branches"]) == 1)
finally: srv.terminate(); srv.wait()
print(f"\n{count} vérifications réussies")
