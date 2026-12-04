/* OmicsExplorer: dependency-free canvas charts for genome-wide volcano and cross-study scatter plots.
 * Used by the omics-visualization Skill page and by the project showcase. Colours come from CSS
 * custom properties on the canvas' ancestors, so light/dark themes work without redrawing logic. */
(function (global) {
  "use strict";
  function css(el, name, fallback) {
    var v = getComputedStyle(el).getPropertyValue(name).trim();
    return v || fallback;
  }
  function niceTicks(min, max, count) {
    var span = max - min, step = Math.pow(10, Math.floor(Math.log10(span / count)));
    var err = span / count / step;
    step *= err >= 7.5 ? 10 : err >= 3.5 ? 5 : err >= 1.5 ? 2 : 1;
    var out = [];
    for (var v = Math.ceil(min / step) * step; v <= max + 1e-9; v += step) out.push(+v.toFixed(6));
    return out;
  }
  function fmtP(nlp) {
    if (nlp >= 320) return "< 1e-320";
    var p = Math.pow(10, -nlp);
    return p < 0.001 ? p.toExponential(2) : p.toFixed(4);
  }

  /* opts: {x:[], y:[], label:[], kind:'volcano'|'scatter', highlights:[{label,x,y,tone,note}],
   *        xLabel, yLabel, alpha, sqrtY, tooltip(i) -> html, onPick(label)} */
  function Chart(canvas, opts) {
    this.canvas = canvas; this.opts = opts; this.focus = null; this.hover = -1;
    this.pad = { l: 58, r: 18, t: 16, b: 44 };
    var self = this, n = opts.x.length;
    var xs = opts.x, ys = opts.y;
    var xmin = Infinity, xmax = -Infinity, ymin = Infinity, ymax = -Infinity;
    for (var i = 0; i < n; i++) {
      if (xs[i] < xmin) xmin = xs[i]; if (xs[i] > xmax) xmax = xs[i];
      if (ys[i] < ymin) ymin = ys[i]; if (ys[i] > ymax) ymax = ys[i];
    }
    var xr = Math.max(Math.abs(xmin), Math.abs(xmax)) * 1.06;
    this.xdom = opts.kind === "volcano" ? [-xr, xr] : [xmin - 0.4, xmax + 0.4];
    this.ydom = opts.kind === "volcano" ? [0, ymax * 1.04] : [ymin - 0.4, ymax + 0.4];
    this.tip = document.createElement("div");
    this.tip.className = "ox-tip"; this.tip.hidden = true;
    canvas.parentNode.style.position = "relative";
    canvas.parentNode.appendChild(this.tip);
    canvas.addEventListener("mousemove", function (e) { self.move(e); });
    canvas.addEventListener("mouseleave", function () { self.hover = -1; self.tip.hidden = true; self.draw(); });
    canvas.addEventListener("click", function () {
      if (self.hover >= 0 && opts.onPick) opts.onPick(opts.label[self.hover]);
    });
    if (global.ResizeObserver) new ResizeObserver(function () { self.resize(); }).observe(canvas);
    this.resize();
  }
  Chart.prototype.sy = function (v) { return this.opts.sqrtY ? Math.sqrt(Math.max(v, 0)) : v; };
  Chart.prototype.px = function (x) {
    var w = this.w - this.pad.l - this.pad.r;
    return this.pad.l + (x - this.xdom[0]) / (this.xdom[1] - this.xdom[0]) * w;
  };
  Chart.prototype.py = function (y) {
    var h = this.h - this.pad.t - this.pad.b, a = this.sy(this.ydom[0]), b = this.sy(this.ydom[1]);
    return this.pad.t + h - (this.sy(y) - a) / (b - a) * h;
  };
  Chart.prototype.resize = function () {
    var r = this.canvas.getBoundingClientRect(), d = global.devicePixelRatio || 1;
    if (!r.width) return;
    this.w = r.width; this.h = r.height;
    this.canvas.width = Math.round(r.width * d); this.canvas.height = Math.round(r.height * d);
    this.ctx = this.canvas.getContext("2d"); this.ctx.setTransform(d, 0, 0, d, 0, 0);
    this.index(); this.draw();
  };
  Chart.prototype.index = function () {
    // bucket grid for nearest-point hover
    var cell = 8, grid = {}, o = this.opts;
    for (var i = 0; i < o.x.length; i++) {
      var k = Math.floor(this.px(o.x[i]) / cell) + ":" + Math.floor(this.py(o.y[i]) / cell);
      (grid[k] || (grid[k] = [])).push(i);
    }
    this.grid = grid; this.cell = cell;
  };
  Chart.prototype.nearest = function (mx, my) {
    var best = -1, bd = 100, c = this.cell, gx = Math.floor(mx / c), gy = Math.floor(my / c);
    for (var dx = -1; dx <= 1; dx++) for (var dy = -1; dy <= 1; dy++) {
      var list = this.grid[(gx + dx) + ":" + (gy + dy)] || [];
      for (var j = 0; j < list.length; j++) {
        var i = list[j], ex = this.px(this.opts.x[i]) - mx, ey = this.py(this.opts.y[i]) - my, d = ex * ex + ey * ey;
        if (d < bd) { bd = d; best = i; }
      }
    }
    return best;
  };
  Chart.prototype.move = function (e) {
    var r = this.canvas.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top;
    var i = this.nearest(mx, my);
    if (i !== this.hover) { this.hover = i; this.draw(); }
    if (i < 0) { this.tip.hidden = true; return; }
    this.tip.innerHTML = this.opts.tooltip ? this.opts.tooltip(i) : this.opts.label[i];
    this.tip.hidden = false;
    var tx = this.px(this.opts.x[i]) + 12, ty = this.py(this.opts.y[i]) - 12;
    if (tx > this.w - 190) tx -= 210;
    this.tip.style.left = tx + "px"; this.tip.style.top = Math.max(0, ty) + "px";
  };
  Chart.prototype.setFocus = function (label) {
    this.focus = null;
    if (label) {
      var key = label.toUpperCase();
      for (var i = 0; i < this.opts.label.length; i++) if ((this.opts.label[i] || "").toUpperCase() === key) { this.focus = i; break; }
    }
    this.draw();
    return this.focus;
  };
  Chart.prototype.draw = function () {
    var c = this.ctx, o = this.opts, el = this.canvas;
    if (!c) return;
    var ink = css(el, "--ink", "#0b0b0b"), muted = css(el, "--muted", "#898781"), grid = css(el, "--grid", "#e1e0d9");
    var up = css(el, "--up", "#e34948"), down = css(el, "--down", "#2a78d6"), bg = css(el, "--dot", "#d6d4cc");
    var same = css(el, "--same", "#6250d6"), opp = css(el, "--opposite", "#eb6834"), surface = css(el, "--surface", "#fcfcfb");
    c.clearRect(0, 0, this.w, this.h);
    c.font = "11px system-ui, -apple-system, 'Segoe UI', 'Microsoft YaHei', sans-serif";
    // grid + ticks
    c.strokeStyle = grid; c.fillStyle = muted; c.lineWidth = 1;
    var self = this;
    niceTicks(this.xdom[0], this.xdom[1], 7).forEach(function (t) {
      var x = Math.round(self.px(t)) + .5;
      c.beginPath(); c.moveTo(x, self.pad.t); c.lineTo(x, self.h - self.pad.b); c.stroke();
      c.textAlign = "center"; c.fillText(t, x, self.h - self.pad.b + 15);
    });
    var yt = o.sqrtY ? [0, 2, 10, 25, 50, 100, 200, 300].filter(function (v) { return v <= self.ydom[1]; }) : niceTicks(this.ydom[0], this.ydom[1], 6);
    yt.forEach(function (t) {
      var y = Math.round(self.py(t)) + .5;
      c.beginPath(); c.moveTo(self.pad.l, y); c.lineTo(self.w - self.pad.r, y); c.stroke();
      c.textAlign = "right"; c.fillText(t, self.pad.l - 6, y + 4);
    });
    c.textAlign = "center"; c.fillStyle = ink;
    c.fillText(o.xLabel || "", this.pad.l + (this.w - this.pad.l - this.pad.r) / 2, this.h - 8);
    c.save(); c.translate(14, this.pad.t + (this.h - this.pad.t - this.pad.b) / 2); c.rotate(-Math.PI / 2);
    c.fillText(o.yLabel || "", 0, 0); c.restore();
    if (o.kind === "volcano") {
      var thr = this.py(-Math.log10(o.alpha || 0.05));
      c.setLineDash([4, 4]); c.strokeStyle = muted; c.beginPath(); c.moveTo(this.pad.l, thr); c.lineTo(this.w - this.pad.r, thr); c.stroke(); c.setLineDash([]);
    } else {
      c.strokeStyle = muted; c.beginPath(); c.moveTo(this.px(0), this.pad.t); c.lineTo(this.px(0), this.h - this.pad.b);
      c.moveTo(this.pad.l, this.py(0)); c.lineTo(this.w - this.pad.r, this.py(0)); c.stroke();
    }
    // points
    var sig = -Math.log10(o.alpha || 0.05);
    for (var i = 0; i < o.x.length; i++) {
      var x = o.x[i], y = o.y[i], col;
      var isSignificant = o.significant ? o.significant[i] : y > sig;
      if (o.kind === "volcano") col = !isSignificant ? bg : x > 0 ? up : x < 0 ? down : bg;
      else col = (x > 0) === (y > 0) ? same : opp;
      c.globalAlpha = o.kind === "volcano" ? (isSignificant ? .5 : .55) : .22;
      c.fillStyle = col;
      var jx = 0, jy = 0;
      if (o.jitter) { jx = (((i * 2654435761) % 1000) / 1000 - .5) * 2 * o.jitter; jy = (((i * 40503 + 17) % 1000) / 1000 - .5) * 2 * o.jitter; }
      c.fillRect(this.px(x + jx) - 1.2, this.py(y + jy) - 1.2, 2.4, 2.4);
    }
    c.globalAlpha = 1;
    // highlights (query genes)
    var hl = o.highlights || [];
    hl.forEach(function (h) {
      var X = self.px(h.x), Y = self.py(h.y);
      c.beginPath(); c.arc(X, Y, 5.5, 0, Math.PI * 2);
      c.fillStyle = h.tone === "opposite" ? opp : h.tone === "same" ? same : ink;
      c.fill(); c.lineWidth = 2; c.strokeStyle = surface; c.stroke();
    });
    var placed = [];
    hl.slice().sort(function (a, b) { return b.y - a.y; }).forEach(function (h) {
      var X = self.px(h.x) + (h.x >= 0 ? 9 : -9), Y = self.py(h.y) + 4;
      for (var k = 0; k < placed.length; k++) if (Math.abs(placed[k][0] - X) < 60 && Math.abs(placed[k][1] - Y) < 12) Y = placed[k][1] + 12;
      placed.push([X, Y]);
      c.textAlign = h.x >= 0 ? "left" : "right"; c.font = "600 11px system-ui, 'Segoe UI', 'Microsoft YaHei', sans-serif";
      c.lineWidth = 3; c.strokeStyle = surface; c.strokeText(h.label, X, Y); c.fillStyle = ink; c.fillText(h.label, X, Y);
    });
    [this.focus, this.hover].forEach(function (i, k) {
      if (i === null || i < 0) return;
      var X = self.px(o.x[i]), Y = self.py(o.y[i]);
      c.beginPath(); c.arc(X, Y, k ? 6 : 9, 0, Math.PI * 2); c.lineWidth = 2; c.strokeStyle = ink; c.stroke();
      if (!k) {
        c.textAlign = "left"; c.font = "700 12px system-ui, 'Segoe UI', 'Microsoft YaHei', sans-serif";
        c.lineWidth = 3; c.strokeStyle = surface; c.strokeText(o.label[i], X + 12, Y - 10); c.fillStyle = ink; c.fillText(o.label[i], X + 12, Y - 10);
      }
    });
  };

  global.OmicsExplorer = { Chart: Chart, fmtP: fmtP };
})(window);
