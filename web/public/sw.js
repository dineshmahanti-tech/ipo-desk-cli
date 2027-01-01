/* WeLoveIPO PWA Service Worker (zero-cost Cloudflare Pages)
 * - Static shell/assets: cache-first with background refresh (supports offline /play, /learn, /tools)
 * - Live *.json feeds: strictly network-first (`cache: "no-store"`), offline stale fallback tagged with `X-WeLoveIPO-Cache: stale`
 */
const SHELL_CACHE = 'weloveipo-shell-v2';
const DATA_CACHE = 'weloveipo-data-v2';
const SHELL_ASSETS = ['/', '/index.html', '/manifest.webmanifest', '/theme-init.js', '/og-card.svg'];

async function cacheValidJson(cache, key, response) {
  if (!response.ok || response.status !== 200) return;
  const contentType = (response.headers.get('Content-Type') || '').toLowerCase();
  if (contentType.includes('text/html')) return;
  const body = await response.clone().text();
  try {
    JSON.parse(body);
  } catch {
    return;
  }
  const headers = new Headers(response.headers);
  headers.set('X-WeLoveIPO-Cached-At', String(Date.now()));
  await cache.put(key, new Response(body, {
    status: response.status,
    statusText: response.statusText,
    headers
  }));
}

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(SHELL_CACHE).then((cache) => cache.addAll(SHELL_ASSETS).catch(() => {}))
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((k) => k !== SHELL_CACHE && k !== DATA_CACHE)
          .map((k) => caches.delete(k))
      )
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  // Live JSON feeds: strictly network-first with `cache: "no-store"`.
  // Strip `?v=<timestamp>` for the cache key so offline fallback matches the latest snapshot without bloating cache storage.
  if (url.pathname.endsWith('.json')) {
    const cacheKey = `${url.origin}${url.pathname}`;
    event.respondWith(
      fetch(req, { cache: 'no-store' })
        .then(async (res) => {
          try {
            await cacheValidJson(await caches.open(DATA_CACHE), cacheKey, res);
          } catch {
            // A cache write failure must not make a valid network response fail.
          }
          return res;
        })
        .catch(async () => {
          const cached = await caches.match(cacheKey);
          if (!cached) {
            return new Response(JSON.stringify({ error: 'offline' }), {
              status: 503,
              headers: { 'Content-Type': 'application/json', 'X-WeLoveIPO-Cache': 'miss' }
            });
          }
          const headers = new Headers(cached.headers);
          headers.set('X-WeLoveIPO-Cache', 'stale');
          return new Response(await cached.text(), { status: 200, headers });
        })
    );
    return;
  }

  // SPA navigation requests: try network first, fall back to cached /index.html so /play, /learn, /tools boot offline.
  if (url.origin === self.location.origin && req.mode === 'navigate') {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res.ok && res.type === 'basic') {
            const copy = res.clone();
            caches.open(SHELL_CACHE).then((c) => c.put('/index.html', copy).catch(() => {}));
          }
          return res;
        })
        .catch(async () => (await caches.match('/index.html')) || (await caches.match('/')))
    );
    return;
  }

  // Same-origin static assets: stale-while-revalidate
  if (url.origin === self.location.origin) {
    event.respondWith(
      caches.match(req).then((cached) => {
        const net = fetch(req)
          .then((res) => {
            if (res.ok && res.type === 'basic') {
              const copy = res.clone();
              caches.open(SHELL_CACHE).then((c) => c.put(req, copy).catch(() => {}));
            }
            return res;
          })
          .catch(() => cached);
        return cached || net;
      })
    );
  }
});
