// Minimal service worker: caches the app shell so the dashboard opens offline.
const CACHE = "lean-ai-shell-v1";
const SHELL = ["/", "/dashboard", "/offline"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE).then((c) => c.addAll(SHELL).catch(() => undefined)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET" || new URL(req.url).origin !== self.location.origin) return;
  // Network first for pages and API; fall back to cache, then offline page.
  event.respondWith(
    fetch(req)
      .then((res) => {
        if (res.ok && !new URL(req.url).pathname.startsWith("/api/")) {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(req, copy));
        }
        return res;
      })
      .catch(() =>
        caches.match(req).then((hit) => hit || (req.mode === "navigate" ? caches.match("/dashboard") : undefined) ||
          new Response("Offline", { status: 503, headers: { "Content-Type": "text/plain" } }))
      )
  );
});
