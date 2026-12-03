// Forjarr como aplicación instalable: siempre va a la red (los datos son en vivo); sin red, la última portada guardada.
self.addEventListener("install", e => { self.skipWaiting(); e.waitUntil(caches.open("forjarr").then(c => c.addAll(["./"]))); });
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET" || new URL(e.request.url).pathname.startsWith("/api/")) return;
  e.respondWith(fetch(e.request).catch(() => caches.match(e.request).then(r => r || caches.match("./"))));
});
