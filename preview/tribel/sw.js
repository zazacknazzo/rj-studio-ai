// Each cache is restricted to public, versioned resources and a generic offline page.
const version = "tribel.public.__BUILD__";
const paths = new Set(__ASSETS__);
self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(version)
      .then((cache) =>
        cache.addAll(
          [...paths].map(
            (path) =>
              new Request(path, { credentials: "omit", redirect: "error", cache: "reload" }),
          ),
        ),
      ),
  );
});
self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((key) => key.startsWith("tribel.public.") && key !== version)
            .map((key) => caches.delete(key)),
        ),
      )
      .then(() => self.clients.claim()),
  );
});
self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET" || req.headers.has("authorization")) return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin || url.search) return;
  if (req.mode === "navigate" && url.pathname === "/") {
    event.respondWith(
      fetch(req).catch(() => caches.open(version).then((c) => c.match("/offline"))),
    );
  } else if (paths.has(url.pathname)) {
    event.respondWith(
      caches.open(version).then(async (cache) => (await cache.match(url.pathname)) || fetch(req)),
    );
  }
});
