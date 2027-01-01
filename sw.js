// L'installation en application a été retirée : ce fichier désinstalle l'ancien service worker chez les visiteurs.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.registration.unregister()));
