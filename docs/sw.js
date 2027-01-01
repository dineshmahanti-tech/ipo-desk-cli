const CACHE_NAME = "ipo-desk-v8";
const CRITICAL_JSON_FILES = [
  "data.json",
  "history.json",
  "track_record.json",
  "analytics.json",
  "meta.json",
  "briefing.json"
];
const CORE_ASSETS = [
  "./",
  "./index.html",
  "./manifest.json"
];

// Install: Cache app shell only (never pre-cache stale JSON payloads)
self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(CORE_ASSETS))
  );
  self.skipWaiting();
});

// Activate: Clean up old caches immediately
self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

// Allow client to trigger immediate activation
self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") {
    self.skipWaiting();
  }
});

// Helper: clone cached response and flag it with X-SW-Cache: stale
function withStaleHeader(response) {
  const headers = new Headers(response.headers);
  headers.set("X-SW-Cache", "stale");
  return response.blob().then((body) =>
    new Response(body, {
      status: response.status,
      statusText: response.statusText,
      headers
    })
  );
}

async function cacheValidJson(cache, key, response) {
  if (!response || response.status !== 200) return;
  const contentType = (response.headers.get("Content-Type") || "").toLowerCase();
  if (contentType.includes("text/html")) return;
  const body = await response.clone().text();
  try {
    JSON.parse(body);
  } catch {
    return;
  }
  const headers = new Headers(response.headers);
  headers.set("X-WeLoveIPO-Cached-At", String(Date.now()));
  await cache.put(key, new Response(body, {
    status: response.status,
    statusText: response.statusText,
    headers
  }));
}

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin) return;

  // Strictly network-first (no-store) for live JSON telemetry files
  const isCriticalJson = CRITICAL_JSON_FILES.some((f) => url.pathname.endsWith("/" + f) || url.pathname === f);
  if (isCriticalJson || url.pathname.endsWith(".json")) {
    event.respondWith(
      fetch(event.request, { cache: "no-store" })
        .then(async (networkResponse) => {
          try {
            await cacheValidJson(await caches.open(CACHE_NAME), url.pathname, networkResponse);
          } catch {
            // A cache write failure must not make a valid network response fail.
          }
          return networkResponse;
        })
        .catch(() =>
          caches.match(url.pathname, { ignoreSearch: true }).then((cached) => {
            if (cached) return withStaleHeader(cached);
            return new Response(
              JSON.stringify({
                status: "stale",
                fetch_status: "failed",
                error_message: "Network unavailable and no cached data found."
              }),
              {
                status: 503,
                headers: { "Content-Type": "application/json", "X-SW-Cache": "offline" }
              }
            );
          })
        )
    );
    return;
  }

  // Network-first (no-store) for HTML navigations so UI updates show on first reload
  if (event.request.mode === "navigate" || url.pathname.endsWith(".html") || url.pathname.endsWith("/")) {
    event.respondWith(
      fetch(event.request, { cache: "no-store" })
        .then((networkResponse) => {
          if (networkResponse && networkResponse.status === 200) {
            const clone = networkResponse.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone));
          }
          return networkResponse;
        })
        .catch(() => caches.match(event.request).then((cached) => cached || caches.match("./index.html")))
    );
    return;
  }

  // Stale-while-revalidate for other static assets
  event.respondWith(
    caches.open(CACHE_NAME).then((cache) =>
      cache.match(event.request).then((cached) => {
        const networkFetch = fetch(event.request)
          .then((resp) => {
            if (resp && resp.status === 200) cache.put(event.request, resp.clone());
            return resp;
          })
          .catch(() => null);
        return cached || networkFetch;
      })
    )
  );
});
