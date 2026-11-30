/* JeleBondhu — dependency-free canvas map (works offline; no tile server, no third-party script).
   Draws coastline, station cells coloured by a caller-supplied function, selection ring and the user's own position (kept on the device). */
(function () {
  "use strict";
  var JB = (window.JB = window.JB || {});

  function ringsOf(geom) {
    if (!geom) { return []; }
    if (geom.type === "Polygon") { return geom.coordinates; }
    if (geom.type === "MultiPolygon") { return [].concat.apply([], geom.coordinates); }
    if (geom.type === "LineString") { return [geom.coordinates]; }
    if (geom.type === "MultiLineString") { return geom.coordinates; }
    return [];
  }

  function BMap(canvas, opts) {
    this.c = canvas; this.ctx = canvas.getContext("2d"); this.opts = opts || {};
    this.rows = []; this.coast = []; this.eez = []; this.landing = [];
    this.view = { cx: 90, cy: 20, scale: 100 };          /* scale = pixels per degree of latitude */
    this.home = null; this.sel = -1; this.me = null; this.pickable = true;
    this.colorOf = this.opts.colorOf || function () { return "#888"; };
    this.glyphOf = this.opts.glyphOf || null;
    this._bind();
  }
  BMap.prototype.setData = function (d) {
    this.rows = d.rows || this.rows;
    this.coast = (d.coast ? [].concat.apply([], (d.coast.features || []).map(function (f) { return ringsOf(f.geometry); })) : this.coast);
    this.eez = (d.eez ? [].concat.apply([], (d.eez.features || []).map(function (f) { return ringsOf(f.geometry); })) : this.eez);
    this.landing = d.landing || this.landing;
    var la = this.rows.map(function (r) { return r[1]; }), lo = this.rows.map(function (r) { return r[2]; });
    var mn = function (a) { return a.reduce(function (x, y) { return Math.min(x, y); }, 1e9); }, mx = function (a) { return a.reduce(function (x, y) { return Math.max(x, y); }, -1e9); };
    this.bbox = [mn(lo) - 0.3, mn(la) - 0.3, mx(lo) + 0.3, mx(la) + 0.3];
    /* typical spacing of cells (degrees): median nearest-neighbour step on a sample */
    var step = 0.083, s = []; for (var i = 0; i < Math.min(this.rows.length, 120); i++) { var r = this.rows[i * Math.floor(this.rows.length / 120 || 1)]; if (!r) { continue; } var b = 9; for (var j = 0; j < this.rows.length; j += 7) { var q = this.rows[j]; var d1 = Math.abs(q[1] - r[1]) + Math.abs(q[2] - r[2]); if (d1 > 0.005 && d1 < b) { b = d1; } } s.push(b); }
    s.sort(function (a, b2) { return a - b2; }); if (s.length) { step = Math.max(0.03, Math.min(0.3, s[Math.floor(s.length / 2)])); }
    this.step = step; this.reset(); return this;
  };
  BMap.prototype._fit = function () {
    var w = this.c.width, h = this.c.height, b = this.bbox || [85, 15, 95, 25];
    var kx = Math.cos(((b[1] + b[3]) / 2) * Math.PI / 180);
    var sc = Math.min(w / ((b[2] - b[0]) * kx), h / (b[3] - b[1]));
    return { cx: (b[0] + b[2]) / 2, cy: (b[1] + b[3]) / 2, scale: sc };
  };
  BMap.prototype.reset = function () { this.resize(); this.home = this._fit(); this.view = { cx: this.home.cx, cy: this.home.cy, scale: this.home.scale }; this.draw(); };
  BMap.prototype.resize = function () {
    var dpr = Math.min(window.devicePixelRatio || 1, 2), w = this.c.clientWidth || 600;
    var asp = this.opts.aspect || 0.9;
    this.c.width = Math.round(w * dpr); this.c.height = Math.round(w * asp * dpr); this.dpr = dpr;
  };
  BMap.prototype.xy = function (lon, lat) {
    var kx = Math.cos(this.view.cy * Math.PI / 180);
    return [this.c.width / 2 + (lon - this.view.cx) * kx * this.view.scale, this.c.height / 2 - (lat - this.view.cy) * this.view.scale];
  };
  BMap.prototype.lonlat = function (x, y) {
    var kx = Math.cos(this.view.cy * Math.PI / 180);
    return [this.view.cx + (x - this.c.width / 2) / (kx * this.view.scale), this.view.cy - (y - this.c.height / 2) / this.view.scale];
  };
  BMap.prototype.draw = function () {
    var ctx = this.ctx, self = this, W = this.c.width, H = this.c.height;
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.fillStyle = "#eaf2f6"; ctx.fillRect(0, 0, W, H);
    /* EEZ outline */
    ctx.strokeStyle = "#5a7b92"; ctx.lineWidth = 1.5 * this.dpr; ctx.setLineDash([8 * this.dpr, 6 * this.dpr]);
    this.eez.forEach(function (ring) { self._path(ring); ctx.stroke(); });
    ctx.setLineDash([]);
    /* stations */
    var px = Math.max(3, this.step * (this.view.scale * Math.cos(this.view.cy * Math.PI / 180)) * 0.92);
    for (var i = 0; i < this.rows.length; i++) {
      var r = this.rows[i], p = this.xy(r[2], r[1]);
      if (p[0] < -px || p[1] < -px || p[0] > W + px || p[1] > H + px) { continue; }
      ctx.fillStyle = this.colorOf(i);
      ctx.fillRect(p[0] - px / 2, p[1] - px / 2, px, px);
      if (px >= 12 && this.glyphOf) { ctx.fillStyle = "#fff"; ctx.font = "bold " + Math.round(px * 0.8) + "px sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(this.glyphOf(i), p[0], p[1] + 1); }
    }
    /* coastline (open lines: stroke only, never filled) */
    ctx.strokeStyle = "#3b3a2e"; ctx.lineWidth = 2 * this.dpr; ctx.lineJoin = "round";
    this.coast.forEach(function (ring) { self._path(ring); ctx.stroke(); });
    /* landing sites */
    ctx.fillStyle = "#0b2a4a";
    this.landing.forEach(function (L) { var p = self.xy(L.lon, L.lat); ctx.beginPath(); ctx.moveTo(p[0], p[1] - 7 * self.dpr); ctx.lineTo(p[0] + 6 * self.dpr, p[1] + 5 * self.dpr); ctx.lineTo(p[0] - 6 * self.dpr, p[1] + 5 * self.dpr); ctx.closePath(); ctx.fill(); });
    /* user position and selection */
    if (this.me) { var m = this.xy(this.me[1], this.me[0]); ctx.fillStyle = "#0a4f9c"; ctx.strokeStyle = "#fff"; ctx.lineWidth = 3 * this.dpr; ctx.beginPath(); ctx.arc(m[0], m[1], 9 * this.dpr, 0, 6.3); ctx.fill(); ctx.stroke(); }
    if (this.sel >= 0) { var s = this.rows[this.sel], q = this.xy(s[2], s[1]); ctx.strokeStyle = "#000"; ctx.lineWidth = 4 * this.dpr; ctx.beginPath(); ctx.arc(q[0], q[1], Math.max(10 * this.dpr, px), 0, 6.3); ctx.stroke(); ctx.strokeStyle = "#ffbf00"; ctx.lineWidth = 2 * this.dpr; ctx.stroke(); }
  };
  BMap.prototype._path = function (ring) {
    var ctx = this.ctx; ctx.beginPath();
    for (var i = 0; i < ring.length; i++) { var p = this.xy(ring[i][0], ring[i][1]); if (i === 0) { ctx.moveTo(p[0], p[1]); } else { ctx.lineTo(p[0], p[1]); } }
  };
  BMap.prototype.pick = function (clientX, clientY) {
    var rc = this.c.getBoundingClientRect(), x = (clientX - rc.left) * (this.c.width / rc.width), y = (clientY - rc.top) * (this.c.height / rc.height);
    var best = -1, bd = 1e12, lim = Math.pow(26 * this.dpr, 2);
    for (var i = 0; i < this.rows.length; i++) { var p = this.xy(this.rows[i][2], this.rows[i][1]), d = (p[0] - x) * (p[0] - x) + (p[1] - y) * (p[1] - y); if (d < bd) { bd = d; best = i; } }
    return bd <= lim ? best : -1;
  };
  BMap.prototype.select = function (i, center) { this.sel = i; if (center && i >= 0) { this.view.cx = this.rows[i][2]; this.view.cy = this.rows[i][1]; } this.draw(); };
  BMap.prototype.setMe = function (lat, lon) { this.me = lat === null ? null : [lat, lon]; this.draw(); };
  BMap.prototype.zoom = function (f, ax, ay) {
    var before = this.lonlat(ax === undefined ? this.c.width / 2 : ax, ay === undefined ? this.c.height / 2 : ay);
    this.view.scale = Math.max(this.home.scale * 0.8, Math.min(this.home.scale * 14, this.view.scale * f));
    var after = this.lonlat(ax === undefined ? this.c.width / 2 : ax, ay === undefined ? this.c.height / 2 : ay);
    this.view.cx += before[0] - after[0]; this.view.cy += before[1] - after[1]; this.draw();
  };
  BMap.prototype._bind = function () {
    var self = this, c = this.c, down = null, moved = false, pts = {}, pinch = 0;
    c.addEventListener("pointerdown", function (e) { c.setPointerCapture(e.pointerId); pts[e.pointerId] = [e.clientX, e.clientY]; down = [e.clientX, e.clientY, self.view.cx, self.view.cy]; moved = false; });
    c.addEventListener("pointermove", function (e) {
      if (!pts[e.pointerId]) { return; }
      pts[e.pointerId] = [e.clientX, e.clientY];
      var ids = Object.keys(pts);
      if (ids.length === 2) {
        var a = pts[ids[0]], b = pts[ids[1]], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
        if (pinch) { self.zoom(d / pinch); } pinch = d; moved = true; return;
      }
      if (!down) { return; }
      var rc = c.getBoundingClientRect(), k = c.width / rc.width, kx = Math.cos(self.view.cy * Math.PI / 180);
      var dx = (e.clientX - down[0]) * k, dy = (e.clientY - down[1]) * k;
      if (Math.abs(dx) + Math.abs(dy) > 6) { moved = true; }
      self.view.cx = down[2] - dx / (kx * self.view.scale); self.view.cy = down[3] + dy / self.view.scale; self.draw();
    });
    function up(e) {
      var wasPinch = Object.keys(pts).length > 1; delete pts[e.pointerId]; pinch = 0;
      if (down && !moved && !wasPinch && self.pickable) { var i = self.pick(e.clientX, e.clientY); if (self.opts.onPick) { self.opts.onPick(i); } }
      down = null;
    }
    c.addEventListener("pointerup", up); c.addEventListener("pointercancel", function (e) { delete pts[e.pointerId]; down = null; pinch = 0; });
    c.addEventListener("wheel", function (e) { e.preventDefault(); var rc = c.getBoundingClientRect(), k = c.width / rc.width; self.zoom(e.deltaY < 0 ? 1.25 : 0.8, (e.clientX - rc.left) * k, (e.clientY - rc.top) * k); }, { passive: false });
    c.addEventListener("keydown", function (e) {
      var kx = Math.cos(self.view.cy * Math.PI / 180), s = 60 / self.view.scale, ok = true;
      if (e.key === "ArrowLeft") { self.view.cx -= s / kx; } else if (e.key === "ArrowRight") { self.view.cx += s / kx; } else if (e.key === "ArrowUp") { self.view.cy += s; } else if (e.key === "ArrowDown") { self.view.cy -= s; }
      else if (e.key === "+" || e.key === "=") { self.zoom(1.3); return; } else if (e.key === "-") { self.zoom(0.77); return; } else { ok = false; }
      if (ok) { e.preventDefault(); self.draw(); }
    });
    window.addEventListener("resize", function () { if (self.rows.length) { var v = { cx: self.view.cx, cy: self.view.cy, scale: self.view.scale / (self.home ? self.home.scale : 1) }; self.resize(); self.home = self._fit(); self.view = { cx: v.cx, cy: v.cy, scale: v.scale * self.home.scale }; self.draw(); } });
  };
  JB.Map = BMap;
})();
