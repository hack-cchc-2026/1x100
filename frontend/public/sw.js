const CACHE_NAME = "aguila-shell-v22";
const SHELL_URLS = [
  "/",
  "/app",
  "/index.html",
  "/manifest.webmanifest",
  "/icon-aguila.svg",
  "/icon-192.png",
  "/icon-512.png",
  "/aguila-avatar.jpg",
  "/demo/Plano_demo_Aguila_A101.pdf",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then(async (cache) => {
        await cache.addAll(SHELL_URLS);
        // El primer documento aún no está controlado por este worker.
        const page = await cache.match("/index.html");
        const html = await page.text();
        const assets = Array.from(html.matchAll(/(?:href|src)=["'](\/assets\/[^"']+)["']/g),
          match => match[1]);
        if (assets.length) await cache.addAll([...new Set(assets)]);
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
  const { request } = event;
  if (request.method !== "GET") {
    return;
  }

  const url = new URL(request.url);
  if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/ws/")) {
    return;
  }

  const isNavigation =
    request.mode === "navigate" ||
    url.pathname === "/" ||
    url.pathname === "/index.html";

  if (isNavigation) {
    event.respondWith(
      fetch(request)
        .then((res) => {
          if (res.ok && res.type === "basic") {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put("/index.html", copy));
          }
          return res;
        })
        .catch(() => caches.match("/index.html"))
    );
    return;
  }

  if (url.origin === self.location.origin && url.pathname.startsWith("/assets/")) {
    event.respondWith(
      // Los módulos con hash tienen contenido fijo. El import dinámico incluye
      // Origin y la precarga no, aunque ambos sean del mismo origen.
      caches.match(request, {ignoreVary: true}).then(
        (cached) =>
          cached ||
          fetch(request).then((res) => {
            if (res.ok && res.type === "basic") {
              const copy = res.clone();
              caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
            }
            return res;
          })
      )
    );
    return;
  }

  event.respondWith(
    fetch(request)
      .then((res) => {
        if (res.ok && res.type === "basic") {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
        }
        return res;
      })
      .catch(() => caches.match(request))
  );
});

