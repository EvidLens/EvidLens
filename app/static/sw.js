// app/static/sw.js - PRODUCTION - Fixes stuck "Installing EvidLens..."
const CACHE = "evidlens-v5"; // BUMPED from v4 - forces old cache delete, matches base.html ?v=2.0.1

const CORE = [
  "/",
  "/static/manifest.webmanifest",
  "/static/css/style.css?v=2.0.1",
  "/static/js/app.js?v=2.0.1",
  "/static/logo.png?v=2.0.1",
  "/static/icons/icon-192.png",
  "/static/icons/icon-512.png",
  "/static/icons/icon-512-maskable.png"
];

self.addEventListener("install", (e) => {
  e.waitUntil(
    caches.open(CACHE)
      .then((c) => c.addAll(CORE))
      .then(() => self.skipWaiting())
      .catch(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.map((k) => (k !== CACHE ? caches.delete(k) : null))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET") return;
  const url = new URL(e.request.url);
  // NEVER cache API / backend - always live, never stale
  if (
    url.pathname.startsWith("/api/") ||
    url.pathname.startsWith("/market/") ||
    url.pathname.startsWith("/reports/") ||
    url.pathname.startsWith("/auth/") ||
    url.pathname.startsWith("/billing/")
  ) {
    return; // bypass SW, go straight to network
  }
  if (url.origin !== self.location.origin) return;
  // For JS / CSS with ?v= - network-first, so a version bump always wins over cache
  if (url.pathname.endsWith(".js") || url.pathname.endsWith(".css")) {
    e.respondWith(
      fetch(e.request)
        .then((res) => {
          if (res.ok) {
            const copy = res.clone();
            caches.open(CACHE).then((c) => c.put(e.request, copy));
          }
          return res;
        })
        .catch(() => caches.match(e.request))
    );
    return;
  }
  e.respondWith(
    fetch(e.request)
      .then((res) => {
        if (res.ok) {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(e.request, copy));
        }
        return res;
      })
      .catch(() => caches.match(e.request))
  );
});
