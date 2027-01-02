// Application installable. Les prix, commandes et comptes (/api) ne sont JAMAIS mis en cache.
const CACHE = 'thaisty-v2';
const SHELL = ['/', '/app.css', '/common.js', '/map.js', '/logo.svg', '/manifest.json', '/app-192.png'];
self.addEventListener('install', e => e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(caches.keys()
  .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())));
// Réseau d'abord ; le cache ne sert que hors connexion.
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin || !SHELL.includes(url.pathname)) return;
  e.respondWith(fetch(e.request).then(r => { if (r.ok) { const copy = r.clone(); caches.open(CACHE).then(c => c.put(url.pathname, copy)); } return r; })
    .catch(() => caches.match(url.pathname)));
});
