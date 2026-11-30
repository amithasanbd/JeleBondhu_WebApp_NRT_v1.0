/* JeleBondhu — shared core: language, data loading, freshness rules, time formatting, geometry.
   Nothing here sends any data anywhere: the app only downloads static files and never uploads a position. */
(function () {
  "use strict";
  var JB = (window.JB = window.JB || {});
  JB.STATES = ["NO_GO", "NO_ADVISORY", "UNKNOWN", "CAUTION", "LOW_POTENTIAL", "FAVOURABLE"];
  /* colour + icon + text together: meaning never depends on colour alone */
  JB.STATE_STYLE = {
    NO_GO: { icon: "✖", color: "#b3261e" }, NO_ADVISORY: { icon: "∅", color: "#5f6b7a" }, UNKNOWN: { icon: "?", color: "#6a4fb3" },
    CAUTION: { icon: "⚠", color: "#b25b00" }, LOW_POTENTIAL: { icon: "▽", color: "#31698a" }, FAVOURABLE: { icon: "✔", color: "#1b7a3d" }
  };
  JB.DATA = "data/";
  JB.lang = "bn";
  JB.tr = {};

  /* ---------- storage that never throws ---------- */
  JB.store = {
    get: function (k) { try { return window.localStorage.getItem("jb." + k); } catch (e) { return null; } },
    set: function (k, v) { try { window.localStorage.setItem("jb." + k, v); } catch (e) { /* private mode: ignore */ } }
  };

  /* ---------- data ---------- */
  JB.load = function (path, opts) {
    var url = JB.DATA + path + (JB.stamp ? "?v=" + encodeURIComponent(JB.stamp) : "");
    return fetch(url, { cache: (opts && opts.cache) || "no-cache" }).then(function (r) {
      if (!r.ok) { throw new Error(path + " " + r.status); }
      return r.json();
    });
  };
  JB.loadTry = function (path) { return JB.load(path).catch(function (e) { console.warn("load failed", path, e); return null; }); };

  /* ---------- language ---------- */
  JB.t = function (key, vars) {
    var s = JB.tr[key];
    if (s === undefined) { return key; }
    if (vars) { Object.keys(vars).forEach(function (k) { s = s.split("{" + k + "}").join(vars[k]); }); }
    return s;
  };
  JB.initI18n = function () {
    var saved = JB.store.get("lang");
    JB.lang = saved === "en" ? "en" : "bn";           /* Bangla-first: default is always Bangla */
    return JB.setLang(JB.lang, true);
  };
  JB.setLang = function (lang, silent) {
    JB.lang = lang === "en" ? "en" : "bn";
    return fetch("translations/translations_" + JB.lang + ".json").then(function (r) { return r.json(); }).then(function (tr) {
      JB.tr = tr;
      document.documentElement.lang = JB.lang;
      if (!silent) { JB.store.set("lang", JB.lang); }
      JB.applyI18n(document);
      document.dispatchEvent(new CustomEvent("jb:lang", { detail: JB.lang }));
    });
  };
  JB.applyI18n = function (root) {
    root.querySelectorAll("[data-i18n]").forEach(function (el) { el.textContent = JB.t(el.getAttribute("data-i18n")); });
    root.querySelectorAll("[data-i18n-aria]").forEach(function (el) { el.setAttribute("aria-label", JB.t(el.getAttribute("data-i18n-aria"))); });
    root.querySelectorAll("[data-i18n-title]").forEach(function (el) { el.setAttribute("title", JB.t(el.getAttribute("data-i18n-title"))); });
    var ttl = JB.t("app.title"); if (ttl !== "app.title") { document.title = ttl; }
  };

  /* ---------- numbers and time (Asia/Dhaka) ---------- */
  JB.num = function (n, digits) {
    if (n === null || n === undefined || isNaN(n)) { return "–"; }
    return Number(n).toLocaleString(JB.lang === "bn" ? "bn-BD" : "en-GB", { maximumFractionDigits: digits === undefined ? 0 : digits });
  };
  JB.fmtTime = function (iso) {
    if (!iso) { return "–"; }
    var d = new Date(iso);
    if (isNaN(d.getTime())) { return "–"; }
    return new Intl.DateTimeFormat(JB.lang === "bn" ? "bn-BD" : "en-GB", { timeZone: "Asia/Dhaka", weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit", hour12: true }).format(d);
  };
  JB.hoursBetween = function (a, b) { return (new Date(b).getTime() - new Date(a).getTime()) / 3600000; };

  /* ---------- freshness: an expired file is never presented as current ---------- */
  JB.freshness = function (manifest, status, now) {
    now = now || new Date();
    var out = { demo: false, advisoryExpired: false, warningsExpired: false, failed: false, stale: false, ageHours: null, missing: false };
    if (!manifest) { out.missing = true; out.advisoryExpired = true; out.warningsExpired = true; return out; }
    out.demo = manifest.data_mode === "DEMO";
    var ea = manifest.expires_utc && manifest.expires_utc.advisory, ew = manifest.expires_utc && manifest.expires_utc.warnings;
    out.advisoryExpired = !ea || now.getTime() > new Date(ea).getTime();
    out.warningsExpired = !ew || now.getTime() > new Date(ew).getTime();
    if (manifest.advisory_run_utc) { out.ageHours = JB.hoursBetween(manifest.advisory_run_utc, now); }
    if (status) { out.failed = status.status === "FAILED"; out.stale = status.status === "STALE"; }
    if (out.failed) { out.advisoryExpired = true; }
    return out;
  };
  /* rule used everywhere: expired advisory -> NO_ADVISORY; expired official-warning information -> never better than CAUTION */
  JB.effectiveState = function (idx, fresh) {
    if (fresh.advisoryExpired || fresh.missing) { return 1; }
    if (fresh.warningsExpired && idx > 3) { return 3; }
    return idx;
  };

  /* ---------- geometry ---------- */
  JB.km = function (lat1, lon1, lat2, lon2) {
    var r = Math.PI / 180, dy = (lat2 - lat1) * 111.195, dx = (lon2 - lon1) * 111.195 * Math.cos(((lat1 + lat2) / 2) * r);
    return Math.sqrt(dx * dx + dy * dy);
  };
  /* stations: array of [id, lat, lon, ...]; returns index and distance in km */
  JB.nearest = function (lat, lon, rows) {
    var best = -1, bd = 1e9;
    for (var i = 0; i < rows.length; i++) { var d = JB.km(lat, lon, rows[i][1], rows[i][2]); if (d < bd) { bd = d; best = i; } }
    return { index: best, km: bd };
  };
  JB.MAX_SNAP_KM = 30;       /* a position farther than this from every cell is "outside the area" */

  /* ---------- small DOM helpers ---------- */
  JB.el = function (tag, attrs, kids) {
    var e = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { if (k === "text") { e.textContent = attrs[k]; } else if (k === "class") { e.className = attrs[k]; } else { e.setAttribute(k, attrs[k]); } });
    (kids || []).forEach(function (c) { e.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
    return e;
  };
  JB.announce = function (msg) { var r = document.getElementById("live"); if (r) { r.textContent = msg; } };
})();
