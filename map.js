// Petite carte OpenStreetMap sans bibliothèque externe : glisser, pincer, zoomer, toucher pour choisir un point.
function MiniMap(el, opts = {}) {
  const S = 256, ALGIERS = [36.7538, 3.0588];
  let center = opts.center || ALGIERS, zoom = opts.zoom || 12, marks = [], polys = [];
  el.innerHTML = '<div class="tiles"></div><svg></svg><div class="zoom"><button type="button" aria-label="+">+</button><button type="button" aria-label="-">−</button></div><div class="credit">© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a></div>';
  const tiles = el.querySelector('.tiles'), svg = el.querySelector('svg'), cache = new Map();
  const project = ([lat, lng], z = zoom) => { const n = S * 2 ** z, s = Math.sin(Math.max(-85, Math.min(85, lat)) * Math.PI / 180);
    return [(lng + 180) / 360 * n, (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * n]; };
  const unproject = ([x, y], z = zoom) => { const n = S * 2 ** z; return [Math.atan(Math.sinh(Math.PI * (1 - 2 * y / n))) * 180 / Math.PI, x / n * 360 - 180]; };
  const origin = () => { const [x, y] = project(center); return [x - el.clientWidth / 2, y - el.clientHeight / 2]; };
  const screen = p => { const [x, y] = project(p), [ox, oy] = origin(); return [x - ox, y - oy]; };
  const at = (x, y) => { const [ox, oy] = origin(); return unproject([ox + x, oy + y]); };
  function draw() {
    if (!el.clientWidth) return;
    const [ox, oy] = origin(), n = 2 ** zoom, used = new Set();
    for (let tx = Math.floor(ox / S); tx * S < ox + el.clientWidth; tx++)
      for (let ty = Math.max(0, Math.floor(oy / S)); ty < n && ty * S < oy + el.clientHeight; ty++) {
        const key = `${zoom}/${tx}/${ty}`; used.add(key);
        let img = cache.get(key);
        if (!img) { img = new Image(); img.alt = ''; img.onerror = () => img.style.visibility = 'hidden'; img.src = `https://tile.openstreetmap.org/${zoom}/${((tx % n) + n) % n}/${ty}.png`; cache.set(key, img); tiles.append(img); }
        img.style.left = tx * S - ox + 'px'; img.style.top = ty * S - oy + 'px';
      }
    for (const [key, img] of cache) if (!used.has(key)) { img.remove(); cache.delete(key); }
    svg.innerHTML = polys.map(p => `<polygon points="${p.map(q => screen(q).join(',')).join(' ')}" fill="#E8953F55" stroke="#D92D1C" stroke-width="2"/>`).join('') +
      marks.map(m => { const [x, y] = screen(m.at); return `<circle cx="${x}" cy="${y}" r="${m.small ? 5 : 10}" fill="${m.small ? '#fff' : '#D92D1C'}" stroke="${m.small ? '#D92D1C' : '#fff'}" stroke-width="3"/>`; }).join('');
  }
  function zoomBy(d, x = el.clientWidth / 2, y = el.clientHeight / 2) {
    const z = Math.max(5, Math.min(19, zoom + d)); if (z === zoom) return;
    const p = at(x, y); zoom = z; const [px, py] = project(p);
    center = unproject([px - x + el.clientWidth / 2, py - y + el.clientHeight / 2]); draw();
  }
  const [plus, minus] = el.querySelectorAll('.zoom button'); plus.onclick = () => zoomBy(1); minus.onclick = () => zoomBy(-1);
  const pts = new Map(); let moved = 0, pinch = 0;
  const local = e => { const r = el.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  el.onpointerdown = e => { if (e.target.closest('button,a')) return; el.setPointerCapture(e.pointerId); pts.set(e.pointerId, local(e)); if (pts.size === 1) moved = 0; pinch = 0; };
  el.onpointermove = e => {
    if (!pts.has(e.pointerId)) return;
    const old = pts.get(e.pointerId), now = local(e); pts.set(e.pointerId, now);
    if (pts.size === 2) {
      const [a, b] = [...pts.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); moved = 99;
      if (!pinch) pinch = d; else if (d > pinch * 1.5 || d < pinch / 1.5) { zoomBy(d > pinch ? 1 : -1, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2); pinch = d; }
      return;
    }
    moved += Math.abs(now[0] - old[0]) + Math.abs(now[1] - old[1]);
    const [x, y] = project(center); center = unproject([x - now[0] + old[0], y - now[1] + old[1]]); draw();
  };
  el.onpointerup = e => { if (!pts.delete(e.pointerId)) return; if (!pts.size && moved < 8 && opts.onTap) { const p = at(...local(e)); opts.onTap(+p[0].toFixed(6), +p[1].toFixed(6)); } };
  el.onpointercancel = e => pts.delete(e.pointerId);
  new ResizeObserver(draw).observe(el);
  return {
    view(p, z) { center = p; if (z) zoom = z; draw(); },
    show(m = [], p = []) { marks = m; polys = p; draw(); },
    get center() { return center; }
  };
}
