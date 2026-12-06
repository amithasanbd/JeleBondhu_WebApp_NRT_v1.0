/* JeleBondhu service worker.
   - App shell: cache-first (works offline).
   - data/*.json: network-first with a short timeout, then the last copy. The page itself decides whether a cached advisory is still inside its
     validity time (manifest.expires_utc); an expired copy is NEVER presented as current. */
const CACHE = "jelebondhu-shell-v2.0.0";
const DATA_CACHE = "jelebondhu-data-v2";
const SHELL = ["./", "index.html", "live.html", "fisher-legacy.html", "scientific.html", "offline.html", "css/styles.css", "js/app.js", "js/maps.js", "js/audio.js", "js/offline.js", "js/fisher.js", "js/scientific.js",
  "translations/translations_bn.json", "translations/translations_en.json", "assets/logo.svg", "assets/icons.svg", "assets/icon-192.png", "assets/icon-512.png", "assets/icon-maskable-512.png", "assets/apple-touch-icon.png", "assets/audio/audio_manifest.json", "manifest.webmanifest"];
self.addEventListener("install", (e) => { e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE && k !== DATA_CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
function timeout(ms) { return new Promise((_, rej) => setTimeout(() => rej(new Error("timeout")), ms)); }
self.addEventListener("fetch", (e) => {
  const req = e.request; if (req.method !== "GET") { return; }
  const url = new URL(req.url); if (url.origin !== location.origin) { return; }
  if (url.pathname.includes("/data/")) {
    e.respondWith(Promise.race([fetch(req, { cache: "no-cache" }), timeout(8000)]).then((res) => { const copy = res.clone(); caches.open(DATA_CACHE).then((c) => c.put(req, copy)); return res; })
      .catch(() => caches.match(req, { ignoreSearch: true }).then((r) => r || new Response("{}", { status: 503, headers: { "Content-Type": "application/json" } }))));
    return;
  }
  // Network-first for pages: previous cache-first policy could display an obsolete
  // homepage indefinitely after successful GitHub Pages deployment.
  if (req.mode === "navigate" || /\/(index|live|scientific|fisher-legacy)\.html$/.test(url.pathname)) {
    e.respondWith(fetch(req, { cache: "no-cache" }).then((res) => {
      if (res.ok) { const copy=res.clone(); caches.open(CACHE).then(c=>c.put(req,copy)); }
      return res;
    }).catch(() => caches.match(req, {ignoreSearch:true}).then(r=>r||caches.match("offline.html"))));
    return;
  }
  e.respondWith(caches.match(req, { ignoreSearch: true }).then((hit) => hit || fetch(req).then((res) => { if (res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(req, copy)); } return res; })));
});
