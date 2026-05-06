const CACHE_NAME = "school-system-v1";

const urlsToCache = [
  "/dashboard",
  "/students",
  "/attendance",
  "/scanner",
  "/bell",
  "/static/bell.mp3"
];

self.addEventListener("install", event => {
  event.waitUntil(
    caches.open(CACHE_NAME)
    .then(cache => {
      return cache.addAll(urlsToCache);
    })
  );
});

self.addEventListener("fetch", event => {
  event.respondWith(
    caches.match(event.request)
    .then(response => {
      return response || fetch(event.request);
    })
  );
});