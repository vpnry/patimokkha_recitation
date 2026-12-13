const CACHE_NAME = "patimokkha-offline-v1";
const PRECACHE_PATHS = [
  "./",
  "./index.html",
  "./patimokkha_cloze.html",
  "./patimokkha_ev_autoscroll.html",
  "./sw-register.js",
  "./manifest.webmanifest",
  "./icon.svg",
];

function resolveUrl(relPath) {
  return new URL(relPath, self.registration.scope).href;
}

function canonicalizeUrl(urlStr) {
  const url = new URL(urlStr);
  url.search = "";
  url.hash = "";
  return url.href;
}

async function responsesDiffer(oldRes, newRes) {
  if (!oldRes) return false;

  const oldEtag = oldRes.headers.get("etag");
  const newEtag = newRes.headers.get("etag");
  if (oldEtag && newEtag) {
    if (oldEtag === newEtag) return false;
    const [oldBody, newBody] = await Promise.all([
      oldRes.clone().text(),
      newRes.clone().text(),
    ]);
    return oldBody !== newBody;
  }

  const oldLM = oldRes.headers.get("last-modified");
  const newLM = newRes.headers.get("last-modified");
  const oldLen = oldRes.headers.get("content-length");
  const newLen = newRes.headers.get("content-length");
  if (oldLM && newLM && oldLM === newLM && (!oldLen || !newLen || oldLen === newLen)) {
    return false;
  }

  const [oldBody, newBody] = await Promise.all([
    oldRes.clone().text(),
    newRes.clone().text(),
  ]);
  return oldBody !== newBody;
}

async function broadcast(payload) {
  const clients = await self.clients.matchAll({
    type: "window",
    includeUncontrolled: true,
  });
  for (const client of clients) {
    client.postMessage(payload);
  }
}

async function storeWithIndexAlias(cache, urlHref, response) {
  await cache.put(urlHref, response.clone());
  const scopeRoot = self.registration.scope;
  const indexHref = resolveUrl("./index.html");
  if (urlHref === scopeRoot) {
    await cache.put(indexHref, response.clone());
  } else if (urlHref === indexHref) {
    await cache.put(scopeRoot, response.clone());
  }
}

async function revalidateUrl(urlHref, cache, notifyClients) {
  const res = await fetch(new Request(urlHref, { cache: "no-cache" }));
  if (!res || !res.ok || res.type === "opaque") {
    return null;
  }

  const oldRes = await cache.match(urlHref);
  const changed = await responsesDiffer(oldRes, res);
  await storeWithIndexAlias(cache, urlHref, res);

  if (changed && notifyClients) {
    await broadcast({ type: "UPDATE_AVAILABLE", url: urlHref });
  }

  return { res, changed };
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    (async () => {
      const cache = await caches.open(CACHE_NAME);
      const uniqueTargets = [
        "./index.html",
        "./patimokkha_cloze.html",
        "./patimokkha_ev_autoscroll.html",
        "./sw-register.js",
        "./manifest.webmanifest",
        "./icon.svg",
      ];
      await Promise.all(
        uniqueTargets.map(async (rel) => {
          const href = resolveUrl(rel);
          const res = await fetch(new Request(href, { cache: "no-cache" }));
          if (!res || !res.ok || res.type === "opaque") {
            throw new Error(`Failed to precache ${href}`);
          }
          await storeWithIndexAlias(cache, href, res);
        }),
      );
    })(),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      const keys = await caches.keys();
      await Promise.all(
        keys.map((key) => (key === CACHE_NAME ? Promise.resolve() : caches.delete(key))),
      );
      await self.clients.claim();
      await broadcast({ type: "OFFLINE_READY" });
    })(),
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;
  if (!request.url.startsWith(self.registration.scope)) return;

  const cleanUrl = canonicalizeUrl(request.url);
  if (cleanUrl === resolveUrl("./sw.js")) return;

  event.respondWith(
    (async () => {
      const cache = await caches.open(CACHE_NAME);
      let cached = await cache.match(cleanUrl);
      if (!cached && request.mode === "navigate" && cleanUrl === self.registration.scope) {
        cached = await cache.match(resolveUrl("./index.html"));
      }

      const fetchTarget =
        cleanUrl === self.registration.scope ? resolveUrl("./index.html") : cleanUrl;

      const networkPromise = revalidateUrl(fetchTarget, cache, Boolean(cached)).catch(
        () => null,
      );

      if (cached) {
        event.waitUntil(networkPromise);
        return cached;
      }

      const result = await networkPromise;
      if (result && result.res) {
        return result.res;
      }

      if (request.mode === "navigate") {
        const fallback = await cache.match(resolveUrl("./index.html"));
        if (fallback) return fallback;
      }

      return new Response("Offline", {
        status: 503,
        statusText: "Service Unavailable",
      });
    })(),
  );
});

self.addEventListener("message", (event) => {
  const data = event.data || {};
  if (data.type === "SKIP_WAITING") {
    self.skipWaiting();
    return;
  }

  if (data.type === "CHECK_UPDATES") {
    event.waitUntil(
      (async () => {
        const cache = await caches.open(CACHE_NAME);
        const targets = [
          "./index.html",
          "./patimokkha_cloze.html",
          "./patimokkha_ev_autoscroll.html",
          "./sw-register.js",
          "./manifest.webmanifest",
          "./icon.svg",
        ];
        let anyChanged = false;
        let successCount = 0;

        await Promise.all(
          targets.map(async (rel) => {
            try {
              const result = await revalidateUrl(resolveUrl(rel), cache, false);
              if (result) {
                successCount += 1;
                if (result.changed) anyChanged = true;
              }
            } catch (e) {}
          }),
        );

        const reply = {
          type: "CHECK_RESULT",
          updated: anyChanged,
          offline: successCount === 0,
        };
        if (event.source && typeof event.source.postMessage === "function") {
          event.source.postMessage(reply);
        } else {
          await broadcast(reply);
        }

        if (anyChanged) {
          await broadcast({ type: "UPDATE_AVAILABLE" });
        }
      })(),
    );
  }
});
