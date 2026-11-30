/* JeleBondhu — Scientific Mode: shows the ingredients, release gates, data confidence and limitations behind the advisory. Display only. */
(function () {
  "use strict";
  var JB = window.JB, $ = function (id) { return document.getElementById(id); };
  var S = { man: null, status: null, adv: null, gj: null, det: null, agree: null, clim: null, stn: null, map: null, sel: -1, layer: "state", vessel: "COUNTRY", fresh: null, byId: {} };
  var RAMP = ["#2c3e8f", "#2a7fb0", "#3bb08f", "#c9d646", "#f2a22c"];       /* low -> high; also readable in greyscale (luminance rises) */
  function ramp(v) { if (v === null || v === undefined || isNaN(v)) { return "#9aa5b1"; } var x = Math.max(0, Math.min(1, v)) * (RAMP.length - 1), i = Math.min(RAMP.length - 2, Math.floor(x)), f = x - i; return mix(RAMP[i], RAMP[i + 1], f); }
  function mix(a, b, f) { var p = function (h) { return [1, 3, 5].map(function (k) { return parseInt(h.substr(k, 2), 16); }); }, A = p(a), B = p(b); return "rgb(" + A.map(function (v, n) { return Math.round(v + (B[n] - v) * f); }).join(",") + ")"; }
  function props(i) { return S.gj ? S.gj.features[i].properties : null; }
  function colorOf(i) {
    var p = props(i); if (!p) { return "#9aa5b1"; }
    if (S.layer === "state") { var k = JB.STATES.indexOf(p["state_" + S.vessel]), e = JB.effectiveState(k < 0 ? 1 : k, S.fresh); return JB.STATE_STYLE[JB.STATES[e]].color; }
    if (S.layer === "pai") { return ramp(p.pai); }
    return ramp(p[S.layer + "_" + S.vessel]);
  }
  function legend() {
    var L = $("legend"); L.textContent = "";
    if (S.layer === "state") { JB.STATES.forEach(function (k) { L.appendChild(JB.el("span", {}, [JB.el("i", { style: "background:" + JB.STATE_STYLE[k].color }), JB.STATE_STYLE[k].icon + " " + JB.t("state." + k)])); }); return; }
    var bar = JB.el("span", {}, [JB.t("legend.low")]); RAMP.forEach(function (c) { bar.appendChild(JB.el("i", { style: "background:" + c })); }); bar.appendChild(document.createTextNode(JB.t("legend.high"))); L.appendChild(bar);
    L.appendChild(JB.el("span", {}, [JB.el("i", { style: "background:#9aa5b1" }), JB.t("legend.missing")]));
  }
  function gates() {
    var t = $("gates"); t.textContent = ""; var g = (S.adv && S.adv.release && S.adv.release.gates) || {};
    t.appendChild(JB.el("tr", {}, [JB.el("th", { text: JB.t("sci.gate") }), JB.el("th", { text: JB.t("sci.value") })]));
    Object.keys(g).forEach(function (k) { t.appendChild(JB.el("tr", {}, [JB.el("td", { text: JB.t("gate." + k) }), JB.el("td", { text: (g[k] ? "✔ " : "✖ ") + JB.t(g[k] ? "sci.true" : "sci.false") })])); });
    $("sci-run").textContent = S.man ? JB.t("foot.data", { t: JB.fmtTime(S.man.advisory_run_utc) }) + " · " + JB.t("sci.mode") + ": " + S.man.data_mode + " · PAI: " + ((S.adv && S.adv.calibration) || "–") : JB.t("banner.nodata");
  }
  function cell() {
    var i = S.sel, t = $("cell-table"); if (i < 0) { return; } $("cell-none").hidden = true; t.hidden = false; t.textContent = "";
    var p = props(i), D = S.det, row = S.stn.rows[i];
    function r(k, v) { t.appendChild(JB.el("tr", {}, [JB.el("th", { text: JB.t(k) }), JB.el("td", { text: v })])); }
    r("sci.c.cell", "#" + row[0] + " · " + row[1].toFixed(3) + "°N " + row[2].toFixed(3) + "°E"); r("sci.c.zone", p.zone + " · " + JB.t("res.depth", { d: JB.num(p.depth_m) }));
    r("sci.c.state", JB.t("state." + p["state_" + S.vessel])); r("sci.c.pai", p.pai === null ? "–" : JB.num(p.pai, 3) + (p.pai_class ? " (" + p.pai_class + ")" : ""));
    r("sci.c.S", JB.num(p["S_" + S.vessel], 2)); r("sci.c.U", JB.num(p["U_" + S.vessel], 2));
    if (D) {
      var f = function (a) { return a && a[i] !== null && a[i] !== undefined ? JB.num(a[i], 2) : "–"; };
      r("sci.c.comp", "PFZI " + f(D.comp && D.comp.pfzi) + " · PPI " + f(D.comp && D.comp.ppi) + " · OHI " + f(D.comp && D.comp.ohi) + " · VI " + f(D.comp && D.comp.vi));
      r("sci.c.return", JB.num(D.return_time_h[S.vessel][i], 1) + " h · " + JB.t("sci.c.landing") + ": " + (D.nearest_landing.sites[D.nearest_landing.index[i]] || "–") + " (" + JB.num(D.nearest_landing.distance_km[i], 0) + " km)");
      r("sci.c.shore", D.nearshore[i] ? JB.t("sci.yes") : JB.t("sci.no"));
    }
    clim(i);
  }
  function clim(i) {
    var cv = $("clim"), x = cv.getContext("2d"), W = cv.width, H = cv.height; x.clearRect(0, 0, W, H);
    if (!S.clim) { x.fillStyle = "#44556a"; x.font = "16px sans-serif"; x.fillText(JB.t("banner.nodata"), 10, 30); return; }
    var k = S.clim.stations.indexOf(S.stn.rows[i][0]); if (k < 0) { return; }
    var v = S.clim.pai_x1000[k].map(function (a) { return a / 1000; }), th = S.clim.thresholds, pad = 34, bw = (W - pad - 10) / 12, ymax = 0.6;
    x.font = "13px sans-serif"; x.textBaseline = "middle"; x.strokeStyle = "#c9d3dd"; x.fillStyle = "#44556a"; x.textAlign = "right";
    [0, 0.2, 0.4, 0.6].forEach(function (g) { var y = H - 26 - (g / ymax) * (H - 40); x.beginPath(); x.moveTo(pad, y); x.lineTo(W - 6, y); x.stroke(); x.fillText(g.toFixed(1), pad - 4, y); });
    v.forEach(function (a, m) { var h = (a / ymax) * (H - 40), c = a >= th["80"] ? "#1b7a3d" : a >= th["60"] ? "#3bb08f" : a >= th["40"] ? "#c9d646" : a >= th["20"] ? "#f2a22c" : "#b3261e"; x.fillStyle = c; x.fillRect(pad + m * bw + 4, H - 26 - h, bw - 8, h); x.fillStyle = "#0b1f33"; x.textAlign = "center"; x.fillText(String(m + 1), pad + m * bw + bw / 2, H - 12); });
    x.setLineDash([6, 4]); x.strokeStyle = "#0b2a4a"; var y80 = H - 26 - (th["80"] / ymax) * (H - 40); x.beginPath(); x.moveTo(pad, y80); x.lineTo(W - 6, y80); x.stroke(); x.setLineDash([]);
  }
  function tables() {
    var a = $("agree"); a.textContent = ""; var m = S.agree;
    if (m) {
      a.appendChild(JB.el("tr", {}, [JB.el("th", { text: JB.t("sci.vessel") }), JB.el("th", { text: "Q" })]));
      Object.keys(m.q_mean).forEach(function (k) { a.appendChild(JB.el("tr", {}, [JB.el("td", { text: JB.t("vessel." + k) }), JB.el("td", { text: JB.num(m.q_mean[k], 2) })])); });
      a.appendChild(JB.el("tr", {}, [JB.el("td", { text: JB.t("sci.models") }), JB.el("td", { text: (m.wave_models || []).join(", ") + (m.single_model ? " (" + JB.t("sci.single") + ")" : "") })]));
    }
    var f = $("files"); f.textContent = ""; var man = S.man; if (!man) { return; }
    $("versions").textContent = "app " + man.versions.app + " · rules " + man.versions.rules + " · spatial " + man.versions.spatial + " · " + man.versions.pai;
    f.appendChild(JB.el("tr", {}, [JB.el("th", { text: "file" }), JB.el("th", { text: "bytes" }), JB.el("th", { text: "sha256" })]));
    man.files.forEach(function (x) { f.appendChild(JB.el("tr", {}, [JB.el("td", { text: x.path }), JB.el("td", { text: JB.num(x.bytes) }), JB.el("td", { class: "small", text: x.sha256.slice(0, 16) + "…" })])); });
    var ul = $("limits"); ul.textContent = ""; for (var n = 1; n <= 8; n++) { var k = "lim." + n; if (JB.t(k) !== k) { ul.appendChild(JB.el("li", { class: "sev1", text: JB.t(k) })); } }
  }
  function draw() { legend(); if (S.map) { S.map.draw(); } gates(); cell(); tables(); }
  function boot() {
    JB.offline.init();
    JB.load("manifest.json").catch(function () { return null; }).then(function (man) {
      S.man = man; JB.stamp = man && man.generated_utc;
      return Promise.all([JB.loadTry("publication_status.json"), JB.loadTry("fisher_lite/latest_advisory.json"), JB.loadTry("scientific/latest_advisory.geojson"), JB.loadTry("scientific/station_details.json"), JB.loadTry("scientific/model_agreement.json"),
                          JB.loadTry("climatology/pai_monthly_lite.json"), JB.loadTry("static/stations_lite.json"), JB.loadTry("static/coastline_lite.json"), JB.loadTry("static/eez_lite.json")]);
    }).then(function (r) {
      S.status = r[0]; S.adv = r[1]; S.gj = r[2]; S.det = r[3]; S.agree = r[4]; S.clim = r[5]; S.stn = r[6];
      S.fresh = JB.freshness(S.man, S.status, new Date()); $("demo-banner").hidden = !S.fresh.demo;
      var b = $("stale-banner"); b.hidden = !(S.fresh.advisoryExpired || S.fresh.failed); b.textContent = JB.t(S.fresh.missing ? "banner.nodata" : "banner.stale");
      if (!S.stn || !S.gj) { gates(); tables(); return; }
      S.stn.rows.forEach(function (row, i) { S.byId[row[0]] = i; });
      S.map = new JB.Map($("map"), { colorOf: colorOf, onPick: function (i) { if (i >= 0) { S.sel = i; S.map.select(i); cell(); } }, aspect: 0.95 });
      S.map.setData({ rows: S.stn.rows, coast: r[7], eez: r[8] });
      $("sel-layer").addEventListener("change", function (e) { S.layer = e.target.value; draw(); }); $("sel-vessel").addEventListener("change", function (e) { S.vessel = e.target.value; draw(); });
      $("z-in").addEventListener("click", function () { S.map.zoom(1.5); }); $("z-out").addEventListener("click", function () { S.map.zoom(0.67); }); $("z-reset").addEventListener("click", function () { S.map.reset(); });
      draw();
    });
    $("btn-lang").addEventListener("click", function () { JB.setLang(JB.lang === "bn" ? "en" : "bn"); });
    document.addEventListener("jb:lang", function () { $("btn-lang").textContent = JB.lang === "bn" ? "English" : "বাংলা"; draw(); });
  }
  JB.initI18n().then(boot);
  JB._sci = { S: S };
})();
