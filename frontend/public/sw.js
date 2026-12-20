const CACHE_NAME = "aguila-shell-dev";
const SHELL_URLS = [
  "/",
  "/app",
  "/index.html",
  "/manifest.webmanifest",
  "/icon-aguila.svg",
  "/icon-192.png",
  "/icon-512.png",
  "/aguila-avatar.jpg",
  "/aguila-hero.jpg",
  "/demo/Plano_demo_Aguila_A101.pdf",
];
const GUIDE_URLS = [
  "/guides/ceramica.jpeg",
  "/guides/silicona.jpeg",
  "/guides/pendiente.jpeg",
  "/guides/aplomo.jpeg",
  "/guides/pintura.jpeg",
  "/guides/sanitario.jpeg",
  "/guides/electrico.jpeg",
];

async function fetchGuide(cache, path) {
  const response = await fetch(path, {cache: "reload"});
  // A missing public file can return the SPA HTML with HTTP 200. Never cache it as a JPEG.
  if (!response.ok || !/^image\/jpeg(?:;|$)/i.test(response.headers.get("content-type") || "")) {
    throw new Error("Guía visual no disponible");
  }
  try {
    await cache.put(path, response.clone());
  } catch {
    // Still display a valid online image if browser storage is unavailable.
  }
  return response;
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then(async (cache) => {
        await cache.addAll(SHELL_URLS.map(path =>
          new Request(new URL(path, self.location.origin), {cache: "reload"})));
        // El primer documento aún no está controlado por este worker.
        const page = await cache.match("/index.html");
        const html = await page.text();
        const assets = Array.from(html.matchAll(/(?:href|src)=["'](\/assets\/[^"']+)["']/g),
          match => match[1]);
        if (assets.length) await cache.addAll([...new Set(assets)]);
        // Each optional reference is independent so a missing image cannot prevent app install.
        // Wait for all seven downloads before completing installation.
        await Promise.allSettled(GUIDE_URLS.map(path => fetchGuide(cache, path)));
      })
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(keys.filter((k) => k.startsWith("aguila-shell-") && k !== CACHE_NAME).map((k) => caches.delete(k)))
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const {request} = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;

  if (GUIDE_URLS.includes(url.pathname)) {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      const cached = await cache.match(url.pathname, {ignoreVary: true});
      if (cached) return cached;
      try { return await fetchGuide(cache, url.pathname); }
      catch { return new Response(null, {status: 404, statusText: "Guía visual no disponible"}); }
    })());
    return;
  }

  const shellPath = ["/", "/app", "/app/", "/index.html"].includes(url.pathname);
  if (shellPath && (request.mode === "navigate" || !url.search)) {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      try {
        const response = await fetch(request, {cache: "no-store"});
        if (response.ok && response.type === "basic" && !response.redirected &&
            /^text\/html(?:;|$)/i.test(response.headers.get("content-type") || "")) {
          try { await cache.put("/index.html", response.clone()); } catch { /* Storage unavailable. */ }
        }
        return response;
      } catch {
        return await cache.match("/index.html") || Response.error();
      }
    })());
    return;
  }

  const isAsset = url.pathname.startsWith("/assets/");
  if (request.mode === "navigate" || (!isAsset && !SHELL_URLS.includes(url.pathname))) return;
  event.respondWith((async () => {
    const cache = await caches.open(CACHE_NAME);
    const cached = await cache.match(request, {ignoreVary: true});
    if (cached) return cached;
    const response = await fetch(request);
    const type = response.headers.get("content-type") || "";
    if (response.ok && response.type === "basic" && !response.redirected &&
        !/^text\/html(?:;|$)/i.test(type) && !/\bno-store\b/i.test(response.headers.get("cache-control") || "")) {
      try { await cache.put(request, response.clone()); } catch { /* Storage unavailable. */ }
    }
    return response;
  })());
});