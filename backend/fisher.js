/* JeleBondhu — Fisher Mode logic (Bangla first). One decision state per place, always shown as colour + icon + words.
   The app only DISPLAYS what the backend published. It never recomputes safety, never relaxes a rule, and never shows climatology as a forecast. */
(function () {
  "use strict";
  var JB = window.JB;
  var REQUIRED = ["NO_GO", "NO_ADVISORY", "UNKNOWN", "CAUTION", "LOW_POTENTIAL", "FAVOURABLE"];       /* the six states, in order of the backend codes 0..5 */
  REQUIRED.forEach(function (s) { console.assert(JB.STATE_STYLE[s] && JB.STATE_STYLE[s].icon, "missing icon for " + s); });
  var LEADS = [0, 24, 48, 72];
  var S = { vessel: "COUNTRY", sel: -1, man: null, status: null, fresh: null, adv: null, warn: null, clos: null, stn: null, fc: {}, byId: {}, map: null, me: null, landing: [] };
  var $ = function (id) { return document.getElementById(id); };

  /* ---------- helpers ---------- */
  function docFor(lead) { if (lead === 0) { return S.adv && S.adv.classes[S.vessel] && S.adv.classes[S.vessel].now; } var d = S.fc[lead]; return d && d.classes && d.classes[S.vessel]; }
  function stateAt(doc, i) { return doc ? JB.effectiveState(doc.st[i], S.fresh) : 1; }
  function zoneName(id) { var z = (S.stn.zones || []).filter(function (x) { return x.id === id; })[0]; return z ? z[JB.lang] : id; }
  function reasonText(code) { var k = "reason." + code; var s = JB.t(k); return s === k ? code : s; }
  function reasonSev(code) { var v = parseInt(JB.t("reason." + code + ".sev"), 10); return isNaN(v) ? 1 : v; }
  function stateLabel(k) { return JB.t("state." + k); }

  /* ---------- banners ---------- */
  function banners() {
    var f = S.fresh, st = $("stale-banner"), msgs = [];
    $("demo-banner").hidden = !f.demo;
    if (f.missing) { msgs.push(JB.t("banner.nodata")); }
    else if (f.failed) { msgs.push(JB.t("banner.failed")); if (f.advisoryExpired) { msgs.push(JB.t("banner.stale")); } }
    else if (f.advisoryExpired) { msgs.push(JB.t("banner.stale")); }
    else if (f.warningsExpired) { msgs.push(JB.t("banner.warnstale")); }
    else if (f.stale) { msgs.push(JB.t("banner.failed")); }
    st.hidden = msgs.length === 0; st.textContent = msgs.join(" ");
  }

  /* ---------- map ---------- */
  function colorOf(i) { var d = docFor(0); return JB.STATE_STYLE[REQUIRED[stateAt(d, i)]].color; }
  function glyphOf(i) { return JB.STATE_STYLE[REQUIRED[stateAt(docFor(0), i)]].icon; }
  function legend() {
    var L = $("legend"); L.textContent = "";
    REQUIRED.forEach(function (k) { L.appendChild(JB.el("span", {}, [JB.el("i", { style: "background:" + JB.STATE_STYLE[k].color }), JB.STATE_STYLE[k].icon + " " + stateLabel(k)])); });
  }
  function mapSummary() {
    var d = S.adv && S.adv.classes[S.vessel], el = $("map-summary");
    if (!d || S.fresh.advisoryExpired) { el.textContent = ""; return; }
    var parts = REQUIRED.map(function (k) { var v = d.shares[k]; return v > 0 ? stateLabel(k) + " " + JB.num(v * 100) + "%" : null; }).filter(Boolean);
    el.textContent = JB.t("map.summary") + " " + parts.join(" · ");
  }

  /* ---------- result for the selected place ---------- */
  function renderResult() {
    var i = S.sel, card = $("state-card");
    if (i < 0) {
      card.className = "state s-NO_ADVISORY"; $("st-icon").textContent = "☝"; $("st-label").textContent = JB.t("res.none.label"); $("st-msg").textContent = JB.t("res.none"); $("st-meta").textContent = "";
      $("timeline").textContent = ""; $("window-text").textContent = ""; $("reasons").textContent = ""; $("details").textContent = ""; $("uncal-note").hidden = true; return;
    }
    var now = docFor(0), k = REQUIRED[stateAt(now, i)], row = S.stn.rows[i];
    card.className = "state s-" + k; $("st-icon").textContent = JB.STATE_STYLE[k].icon; $("st-label").textContent = stateLabel(k);
    $("st-msg").textContent = S.fresh.advisoryExpired ? JB.t("banner.stale") : JB.t("state." + k + ".msg");
    $("st-meta").textContent = JB.t("res.zone", { z: zoneName(row[4]) }) + " · " + JB.t("res.depth", { d: JB.num(row[3]) }) + " · " + JB.t("res.valid", { t: JB.fmtTime(now && now.valid_utc) });
    var un = $("uncal-note"); un.hidden = !(S.adv && S.adv.release && !S.adv.release.favourable_allowed); un.textContent = JB.t("pai.uncal");
    renderTimeline(); renderWindow(); renderReasons(); renderDetails(); JB.announce(stateLabel(k));
  }
  function renderTimeline() {
    var T = $("timeline"); T.textContent = "";
    LEADS.forEach(function (lead) {
      var d = docFor(lead), slot = JB.el("div", { class: "slot" });
      if (!d) { slot.appendChild(JB.el("div", { class: "t", text: lead === 0 ? JB.t("lead.now") : JB.t("lead.n", { n: JB.num(lead) }) })); slot.appendChild(JB.el("div", { class: "i", text: "…" })); slot.appendChild(JB.el("div", { class: "l", text: JB.t("lead.loading") })); T.appendChild(slot); return; }
      var k = REQUIRED[stateAt(d, S.sel)], css = JB.STATE_STYLE[k];
      slot.style.borderColor = css.color;
      slot.appendChild(JB.el("div", { class: "t", text: lead === 0 ? JB.t("lead.now") : JB.t("lead.n", { n: JB.num(lead) }) }));
      slot.appendChild(JB.el("div", { class: "i", text: css.icon, style: "color:" + css.color }));
      slot.appendChild(JB.el("div", { class: "l", text: stateLabel(k), style: "color:" + css.color }));
      slot.appendChild(JB.el("div", { class: "small muted", text: JB.fmtTime(d.valid_utc) }));
      T.appendChild(slot);
    });
  }
  function renderWindow() {
    var c = S.adv.classes[S.vessel], i = S.sel, p = $("window-text");
    if (S.fresh.advisoryExpired) { p.textContent = JB.t("banner.stale"); return; }
    var len = c.best_len_h[i], start = c.best_start_h[i];
    if (len > 0 && start >= 0) {
      var t0 = new Date(new Date(S.adv.window.start_utc).getTime() + start * 3600000).toISOString();
      p.textContent = JB.t("res.window.yes", { t: JB.fmtTime(t0), len: JB.num(len) });
    } else { p.textContent = JB.t("res.window.none"); }
  }
  function renderReasons() {
    var ul = $("reasons"); ul.textContent = ""; var d = docFor(0), codes = [];
    if (S.fresh.advisoryExpired) { codes = ["ADVISORY_WITHDRAWN"]; }
    else if (d) { codes = (d.rs[S.sel] || []).map(function (ix) { return S.adv.reason_codes[ix]; }); }
    if (S.fresh.warningsExpired && codes.indexOf("BMD_STALE") < 0) { codes.push("BMD_STALE"); }
    codes = codes.filter(function (c, n) { return c && codes.indexOf(c) === n; }).sort(function (a, b) { return reasonSev(b) - reasonSev(a); });
    if (!codes.length) { ul.appendChild(JB.el("li", { class: "sev0", text: JB.t("res.noreason") })); return; }
    codes.forEach(function (c) { ul.appendChild(JB.el("li", { class: "sev" + reasonSev(c), text: reasonText(c) })); });
    S.reasonCodes = codes;
  }
  function renderDetails() {
    var d = docFor(0), t = $("details"), i = S.sel; t.textContent = "";
    if (!d || S.fresh.advisoryExpired) { return; }
    function row(k, v) { t.appendChild(JB.el("tr", {}, [JB.el("th", { text: JB.t(k) }), JB.el("td", { text: v })])); }
    row("d.weather", JB.num(d.s[i]) + " / 100"); row("d.rules", JB.num(d.u[i]) + " / 100"); row("d.conf", JB.num(d.c[i]) + "%");
    row("d.potential", d.a[i] >= 0 ? JB.num(d.a[i] / 1000, 2) : "–"); row("d.cell", "#" + S.stn.rows[i][0] + " · " + S.stn.rows[i][1].toFixed(2) + "°N, " + S.stn.rows[i][2].toFixed(2) + "°E");
  }

  /* ---------- cards: official warning, closures, picks ---------- */
  function renderWarning() {
    var b = $("warn-body"); b.textContent = ""; var w = S.warn, state = (w && w.state) || "UNKNOWN";
    if (S.fresh.warningsExpired || !w) { state = "UNKNOWN"; }
    var danger = state === "STORM_OR_DANGER", ok = state === "NONE_FRESH";
    b.appendChild(JB.el("p", { class: "chip", style: "color:" + (danger ? "#b3261e" : ok ? "#1b7a3d" : "#6a4fb3"), text: (danger ? "✖ " : ok ? "✔ " : "? ") + JB.t("bmd." + state) }));
    if (w && w.issued_utc && state !== "UNKNOWN") { b.appendChild(JB.el("p", { class: "small", text: JB.t("warn.issued", { t: JB.fmtTime(w.issued_utc) }) })); }
    b.appendChild(JB.el("p", { class: "disclaimer", text: JB.t("warn.check") }));
  }
  function renderClosures() {
    var b = $("closure-body"); b.textContent = ""; var c = S.clos;
    if (!c) { b.appendChild(JB.el("p", { text: JB.t("closure.nodata") })); return; }
    if (!c.calendar_current) { b.appendChild(JB.el("p", { class: "banner stale", text: JB.t("closure.notcurrent") })); }
    var act = (c.summary && c.summary.active_no_go) || [], unv = (c.summary && c.summary.unverified_overlap) || [];
    b.appendChild(JB.el("p", { class: "small muted", text: JB.t("closure.scope") }));
    var ul = JB.el("ul", { class: "reasons" });
    act.forEach(function (id) { ul.appendChild(JB.el("li", { class: "sev3", text: reasonText(id) })); });
    unv.forEach(function (id) { ul.appendChild(JB.el("li", { class: "sev1", text: reasonText(id) + " — " + JB.t("closure.unverified") })); });
    if (!act.length && !unv.length) { ul.appendChild(JB.el("li", { class: "sev0", text: JB.t("closure.none") })); }
    b.appendChild(ul);
  }
  function renderPicks() {
    var ul = $("picks"), c = S.adv && S.adv.classes[S.vessel]; ul.textContent = "";
    $("picks-note").textContent = c && c.experimental_ranking ? JB.t("picks.note") : "";
    if (!c || S.fresh.advisoryExpired || !c.top.length) { ul.appendChild(JB.el("li", { class: "sev1", text: JB.t("picks.none") })); return; }
    c.top.slice(0, 5).forEach(function (p) {
      var idx = S.byId[p.station_id], k = p.state, li = JB.el("li", { class: "sev1" });
      var btn = JB.el("button", { class: "btn", type: "button", text: JB.t("picks.show") }); btn.addEventListener("click", function () { choose(idx, true); document.getElementById("result").scrollIntoView({ behavior: "smooth" }); });
      li.appendChild(JB.el("span", { class: "chip", style: "color:" + JB.STATE_STYLE[k].color, text: JB.STATE_STYLE[k].icon + " " + stateLabel(k) }));
      li.appendChild(document.createTextNode(" " + zoneName(p.zone) + " · " + JB.num(p.lat, 2) + "°N " + JB.num(p.lon, 2) + "°E "));
      li.appendChild(btn); ul.appendChild(li);
    });
  }
  function footer() {
    var m = S.man;
    $("foot-data").textContent = m ? JB.t("foot.data", { t: JB.fmtTime(m.advisory_run_utc) }) + " · v" + (m.versions && m.versions.app) : JB.t("banner.nodata");
    var A = JB.audio, r = $("foot-review"); r.textContent = (A.reviewed === false ? JB.t("note.review") : "");
  }

  /* ---------- selection ---------- */
  function choose(i, center) {
    S.sel = i; S.map.select(i, !!center); renderResult();
    [24, 48, 72].forEach(function (L) { if (S.fc[L] === undefined) { S.fc[L] = null; JB.loadTry("forecasts/forecast_" + L + "h.json").then(function (d) { S.fc[L] = d; if (S.sel >= 0) { renderTimeline(); } }); } });
  }
  function setVessel(v) {
    S.vessel = v; JB.store.set("vessel", v);
    document.querySelectorAll("#vessels [data-vessel]").forEach(function (b) { b.setAttribute("aria-checked", b.getAttribute("data-vessel") === v ? "true" : "false"); });
    S.map && S.map.draw(); mapSummary(); renderPicks(); renderResult();
  }
  function locate() {
    if (!navigator.geolocation) { JB.announce(JB.t("loc.none")); $("map-summary").textContent = JB.t("loc.none"); return; }
    navigator.geolocation.getCurrentPosition(function (p) {
      var n = JB.nearest(p.coords.latitude, p.coords.longitude, S.stn.rows); S.map.setMe(p.coords.latitude, p.coords.longitude);
      if (n.km > JB.MAX_SNAP_KM) { S.sel = -1; S.map.select(-1); renderResult(); $("st-msg").textContent = JB.t("res.outside"); JB.announce(JB.t("res.outside")); }
      else { choose(n.index, true); }
    }, function () { $("map-summary").textContent = JB.t("loc.denied"); JB.announce(JB.t("loc.denied")); }, { enableHighAccuracy: false, timeout: 15000, maximumAge: 300000 });
  }
  function listen() {
    var A = JB.audio; if (A.status === "playing") { A.stop(); return; }
    var entries = [];
    if (S.sel < 0) { entries.push({ text: JB.t("res.none") }); }
    else {
      var k = REQUIRED[stateAt(docFor(0), S.sel)];
      entries.push({ text: stateLabel(k) }); entries.push({ id: "state." + k, text: JB.t("state." + k + ".msg") });
      (S.reasonCodes || []).slice(0, 3).forEach(function (c) { entries.push({ id: "reason." + c, text: reasonText(c) }); });
    }
    var w = S.fresh.warningsExpired || !S.warn ? "UNKNOWN" : S.warn.state; entries.push({ text: JB.t("bmd." + w) }); entries.push({ text: JB.t("warn.check") });
    A.say(entries).then(function (r) { if (r === "novoice") { $("map-summary").textContent = JB.t("audio.novoice"); } else if (r === "nospeech") { $("map-summary").textContent = JB.t("audio.nospeech"); } });
  }
  function relabelButtons() {
    var A = JB.audio, b = $("btn-listen"); b.querySelector("[data-i18n]").textContent = JB.t(A.status === "playing" ? "btn.stop" : "btn.listen");
    $("btn-lang").textContent = JB.lang === "bn" ? "English" : "বাংলা"; $("btn-lang").setAttribute("lang", JB.lang === "bn" ? "en" : "bn");
  }

  /* ---------- boot ---------- */
  function redrawAll() { banners(); legend(); relabelButtons(); if (S.map) { S.map.draw(); } mapSummary(); renderWarning(); renderClosures(); renderPicks(); renderResult(); footer(); }
  function boot() {
    JB.offline.init(); JB.audio.init();
    JB.load("manifest.json").catch(function () { return null; }).then(function (man) {
      S.man = man; JB.stamp = man && man.generated_utc;
      return Promise.all([JB.loadTry("publication_status.json"), JB.loadTry("fisher_lite/latest_advisory.json"), JB.loadTry("warnings/active_warnings.json"), JB.loadTry("warnings/closure_status.json"),
                          JB.loadTry("static/stations_lite.json"), JB.loadTry("static/coastline_lite.json"), JB.loadTry("static/eez_lite.json"), JB.loadTry("static/landing_lite.json")]);
    }).then(function (r) {
      S.status = r[0]; S.adv = r[1]; S.warn = r[2]; S.clos = r[3]; S.stn = r[4]; S.landing = (r[7] && r[7].sites) || [];
      S.fresh = JB.freshness(S.man, S.status, new Date()); if (S.adv && S.adv.data_mode === "DEMO") { S.fresh.demo = true; } if (!S.adv) { S.fresh.advisoryExpired = true; S.fresh.missing = true; }
      if (!S.stn) { $("map-summary").textContent = JB.t("banner.nodata"); banners(); return; }
      S.stn.rows.forEach(function (row, ix) { S.byId[row[0]] = ix; });
      if (!S.adv) { S.adv = { classes: { COUNTRY: stub(), MECH: stub(), TRAWLER: stub() }, window: { start_utc: new Date().toISOString() }, reason_codes: [], release: { favourable_allowed: false } }; }
      S.map = new JB.Map($("map"), { colorOf: colorOf, glyphOf: glyphOf, onPick: function (i) { if (i >= 0) { choose(i, false); } }, aspect: 0.95 });
      S.map.setData({ rows: S.stn.rows, coast: r[5], eez: r[6], landing: S.landing });
      S.landing.forEach(function (L, n) { $("sel-landing").appendChild(JB.el("option", { value: String(n), text: JB.lang === "bn" && L.name_bn ? L.name_bn : L.name })); });
      wire(); var v = JB.store.get("vessel"); setVessel(v && ["COUNTRY", "MECH", "TRAWLER"].indexOf(v) >= 0 ? v : "COUNTRY");
      redrawAll();
    });
  }
  function stub() { var n = 2125, z = function () { return new Array(n).fill(1); }; return { now: { st: z(), s: z(), u: z(), a: z(), c: z(), rs: z().map(function () { return []; }), valid_utc: null }, shares: { NO_ADVISORY: 1 }, top: [], best_len_h: z(), best_start_h: z(), experimental_ranking: true }; }
  function wire() {
    document.querySelectorAll("#vessels [data-vessel]").forEach(function (b) { b.addEventListener("click", function () { setVessel(b.getAttribute("data-vessel")); }); });
    $("btn-locate").addEventListener("click", locate); $("btn-listen").addEventListener("click", listen);
    $("btn-lang").addEventListener("click", function () { JB.setLang(JB.lang === "bn" ? "en" : "bn"); });
    $("btn-big").addEventListener("click", function () { var on = document.documentElement.getAttribute("data-big") !== "1"; document.documentElement.setAttribute("data-big", on ? "1" : "0"); $("btn-big").setAttribute("aria-pressed", on ? "true" : "false"); JB.store.set("big", on ? "1" : "0"); if (S.map) { S.map.reset(); } });
    if (JB.store.get("big") === "1") { document.documentElement.setAttribute("data-big", "1"); $("btn-big").setAttribute("aria-pressed", "true"); }
    $("z-in").addEventListener("click", function () { S.map.zoom(1.5); }); $("z-out").addEventListener("click", function () { S.map.zoom(0.67); }); $("z-reset").addEventListener("click", function () { S.map.reset(); });
    $("sel-landing").addEventListener("change", function (e) {
      if (e.target.value === "") { return; } var L = S.landing[+e.target.value], n = JB.nearest(L.lat, L.lon, S.stn.rows);
      if (n.km > 60) { $("map-summary").textContent = JB.t("res.outside"); return; } S.map.setMe(L.lat, L.lon); choose(n.index, true);
    });
    document.addEventListener("jb:lang", function () { redrawAll(); });
    document.addEventListener("jb:audio", relabelButtons);
  }
  JB.initI18n().then(boot);
  JB._fisher = { S: S, choose: choose, setVessel: setVessel };      /* exposed for the automated page test */
})();
