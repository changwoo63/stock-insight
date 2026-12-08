/* 의존성 없는 작은 SVG 차트 (선·막대·산점도). 모든 차트에 호버 툴팁이 있습니다. */
(function () {
  const NS = "http://www.w3.org/2000/svg";
  const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  const el = (tag, attrs, parent) => {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  };
  const txt = (parent, x, y, s, attrs = {}) => { const t = el("text", { x, y, ...attrs }, parent); t.textContent = s; return t; };

  function niceTicks(min, max, count = 5) {
    if (min === max) { min -= 1; max += 1; }
    const span = max - min, step0 = span / count;
    const mag = Math.pow(10, Math.floor(Math.log10(step0)));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => span / s <= count) || 10 * mag;
    const lo = Math.floor(min / step) * step, hi = Math.ceil(max / step) * step;
    const out = [];
    for (let v = lo; v <= hi + step / 2; v += step) out.push(+v.toFixed(10));
    return out;
  }
  const fmtNum = (v) => {
    const a = Math.abs(v);
    if (a >= 1e12) return (v / 1e12).toFixed(a >= 1e13 ? 0 : 1) + "조";
    if (a >= 1e8) return Math.round(v / 1e8).toLocaleString("ko-KR") + "억";
    if (a >= 1e4) return Math.round(v / 1e4).toLocaleString("ko-KR") + "만";
    return Math.round(v).toLocaleString("ko-KR");
  };

  function setup(host, pad) {
    host.innerHTML = "";
    const W = host.clientWidth || 600, H = host.clientHeight || 260;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: "none" }, host);
    const tip = document.createElement("div");
    tip.className = "tip";
    host.appendChild(tip);
    return { svg, tip, W, H, x0: pad.l, x1: W - pad.r, y0: H - pad.b, y1: pad.t };
  }
  function showTip(c, title, rows, px, py) {
    const tip = c.tip;
    tip.replaceChildren();
    const t = document.createElement("div"); t.className = "t"; t.textContent = title; tip.appendChild(t);
    rows.forEach((r) => {
      const d = document.createElement("div"); d.className = "r";
      const i = document.createElement("i"); i.style.borderColor = r.color; if (r.dash) i.style.borderTopStyle = "dashed";
      const b = document.createElement("b"); b.textContent = r.value;
      const s = document.createElement("span"); s.textContent = r.name;
      d.append(i, b, s); tip.appendChild(d);
    });
    tip.style.display = "block";
    const w = tip.offsetWidth;
    tip.style.left = Math.min(Math.max(px + 12, 0), c.W - w) + "px";
    tip.style.top = Math.max(py - 10, 0) + "px";
  }
  function yAxis(c, ticks, ys, fmt) {
    ticks.forEach((v) => {
      const y = ys(v);
      el("line", { x1: c.x0, x2: c.x1, y1: y, y2: y, class: v === 0 ? "base" : "grid" }, c.svg);
      txt(c.svg, c.x0 - 6, y + 4, fmt(v), { "text-anchor": "end" });
    });
  }
  function legend(host, series) {
    const lg = document.createElement("div"); lg.className = "legend";
    series.forEach((s) => {
      const span = document.createElement("span");
      const i = document.createElement("i"); i.style.borderColor = s.color; if (s.dash) i.style.borderTopStyle = "dashed";
      span.append(i, document.createTextNode(s.name)); lg.appendChild(span);
    });
    host.parentNode.insertBefore(lg, host);
  }

  /* 선 그래프: opts = {x:[label], series:[{name, values, color, dash, endLabel}], yFmt, legend} */
  function line(host, opts) {
    const draw = () => {
      const c = setup(host, { l: 52, r: opts.endPad || 12, t: 10, b: 24 });
      const all = opts.series.flatMap((s) => s.values).filter((v) => v != null);
      if (!all.length) return;
      const ticks = niceTicks(Math.min(...all), Math.max(...all));
      const yMin = ticks[0], yMax = ticks[ticks.length - 1];
      const n = opts.x.length;
      const xs = (i) => c.x0 + (c.x1 - c.x0) * (n === 1 ? 0.5 : i / (n - 1));
      const ys = (v) => c.y0 - (c.y0 - c.y1) * (v - yMin) / (yMax - yMin);
      const yFmt = opts.yFmt || fmtNum;
      yAxis(c, ticks, ys, yFmt);
      // x 라벨: 연도가 바뀌는 지점
      let lastYear = null, lastX = -99;
      opts.x.forEach((d, i) => {
        const yr = String(d).slice(0, 4);
        if (yr !== lastYear && xs(i) - lastX > 40) { txt(c.svg, xs(i), c.y0 + 16, yr, { "text-anchor": "middle" }); lastX = xs(i); }
        lastYear = yr;
      });
      opts.series.forEach((s) => {
        let d = "", pen = false;
        s.values.forEach((v, i) => {
          if (v == null) { pen = false; return; }
          d += (pen ? "L" : "M") + xs(i).toFixed(1) + "," + ys(v).toFixed(1); pen = true;
        });
        el("path", { d, fill: "none", stroke: s.color, "stroke-width": s.width || 2, "stroke-dasharray": s.dash || "", "stroke-linejoin": "round", "stroke-linecap": "round" }, c.svg);
        if (s.endLabel) {
          let i = s.values.length - 1; while (i >= 0 && s.values[i] == null) i--;
          if (i >= 0) txt(c.svg, xs(i) + 6, ys(s.values[i]) + 4, s.endLabel, { class: "lbl" });
        }
        if (s.points) s.values.forEach((v, i) => { if (v != null) el("circle", { cx: xs(i), cy: ys(v), r: 3.5, fill: s.color, class: "ring" }, c.svg); });
      });
      // 크로스헤어 + 툴팁
      const xh = el("line", { y1: c.y1, y2: c.y0, class: "xh", visibility: "hidden" }, c.svg);
      const hit = el("rect", { x: c.x0, y: 0, width: c.x1 - c.x0, height: c.H, fill: "transparent" }, c.svg);
      const move = (ev) => {
        const r = c.svg.getBoundingClientRect();
        const mx = (ev.clientX - r.left) * c.W / r.width;
        const i = Math.max(0, Math.min(n - 1, Math.round((mx - c.x0) / (c.x1 - c.x0) * (n - 1))));
        xh.setAttribute("x1", xs(i)); xh.setAttribute("x2", xs(i)); xh.setAttribute("visibility", "visible");
        const rows = opts.series.filter((s) => s.values[i] != null).map((s) => ({ name: s.name, value: (s.tipFmt || yFmt)(s.values[i]), color: s.color, dash: s.dash }));
        showTip(c, opts.x[i], rows, xs(i) * r.width / c.W, ev.clientY - r.top);
      };
      hit.addEventListener("pointermove", move);
      hit.addEventListener("pointerleave", () => { c.tip.style.display = "none"; xh.setAttribute("visibility", "hidden"); });
    };
    if (opts.legend) legend(host, opts.series);
    draw(); new ResizeObserver(debounce(draw)).observe(host);
  }

  /* 막대: opts = {labels, values, fmt, color(v)} */
  function bar(host, opts) {
    const draw = () => {
      const c = setup(host, { l: 48, r: 8, t: 18, b: 24 });
      const vals = opts.values.map((v) => v ?? 0);
      const ticks = niceTicks(Math.min(0, ...vals), Math.max(0, ...vals), 4);
      const yMin = ticks[0], yMax = ticks[ticks.length - 1];
      const ys = (v) => c.y0 - (c.y0 - c.y1) * (v - yMin) / (yMax - yMin);
      const fmt = opts.fmt || fmtNum;
      yAxis(c, ticks, ys, opts.axisFmt || fmt);
      const n = vals.length, slot = (c.x1 - c.x0) / n, bw = Math.min(56, slot * 0.6);
      opts.values.forEach((v, i) => {
        const cx = c.x0 + slot * (i + 0.5);
        txt(c.svg, cx, c.y0 + 16, opts.labels[i], { "text-anchor": "middle" });
        if (v == null) return;
        const y = ys(Math.max(v, 0)), h = Math.max(1, Math.abs(ys(v) - ys(0)));
        const r = Math.min(4, bw / 2, h);
        const color = opts.color ? opts.color(v) : css("--s1");
        // 기준선 쪽은 각지고 끝만 둥근 막대
        const x = cx - bw / 2, top = v >= 0;
        const y0 = top ? y : ys(0), y1 = y0 + h;
        const d = top
          ? `M${x},${y1}V${y0 + r}Q${x},${y0} ${x + r},${y0}H${x + bw - r}Q${x + bw},${y0} ${x + bw},${y0 + r}V${y1}Z`
          : `M${x},${y0}V${y1 - r}Q${x},${y1} ${x + r},${y1}H${x + bw - r}Q${x + bw},${y1} ${x + bw},${y1 - r}V${y0}Z`;
        const p = el("path", { d, fill: color }, c.svg);
        if (opts.valueLabels) txt(c.svg, cx, top ? y0 - 5 : y1 + 13, fmt(v), { "text-anchor": "middle", class: "lbl" });
        const hit = el("rect", { x: c.x0 + slot * i, y: c.y1, width: slot, height: c.y0 - c.y1, fill: "transparent" }, c.svg);
        hit.addEventListener("pointermove", (ev) => {
          const rr = c.svg.getBoundingClientRect();
          p.setAttribute("opacity", ".8");
          showTip(c, opts.tipTitle ? opts.tipTitle(i) : opts.labels[i], [{ name: opts.name || "", value: fmt(v), color }], cx * rr.width / c.W, ev.clientY - rr.top);
        });
        hit.addEventListener("pointerleave", () => { p.removeAttribute("opacity"); c.tip.style.display = "none"; });
      });
    };
    draw(); new ResizeObserver(debounce(draw)).observe(host);
  }

  /* 산점도: opts = {points:[[label,x,y]], xFmt, yFmt, color} */
  function scatter(host, opts) {
    const draw = () => {
      const c = setup(host, { l: 48, r: 12, t: 10, b: 28 });
      const P = opts.points;
      if (!P.length) { txt(c.svg, c.W / 2, c.H / 2, "데이터가 부족해요", { "text-anchor": "middle" }); return; }
      const xt = niceTicks(Math.min(0, ...P.map((p) => p[1])), Math.max(0, ...P.map((p) => p[1])), 5);
      const yt = niceTicks(Math.min(0, ...P.map((p) => p[2])), Math.max(0, ...P.map((p) => p[2])), 5);
      const xs = (v) => c.x0 + (c.x1 - c.x0) * (v - xt[0]) / (xt[xt.length - 1] - xt[0]);
      const ys = (v) => c.y0 - (c.y0 - c.y1) * (v - yt[0]) / (yt[yt.length - 1] - yt[0]);
      yAxis(c, yt, ys, opts.yFmt);
      xt.forEach((v) => {
        el("line", { x1: xs(v), x2: xs(v), y1: c.y1, y2: c.y0, class: v === 0 ? "base" : "grid" }, c.svg);
        txt(c.svg, xs(v), c.y0 + 16, opts.xFmt(v), { "text-anchor": "middle" });
      });
      const color = opts.color || css("--s1");
      const last = P.length - 1;
      P.forEach((p, i) => {
        const dot = el("circle", { cx: xs(p[1]), cy: ys(p[2]), r: i === last ? 6 : 4.5, fill: color, class: "ring", opacity: i === last ? 1 : 0.75 }, c.svg);
        if (i === last) txt(c.svg, xs(p[1]) + 9, ys(p[2]) + 4, "최근", { class: "lbl" });
        const hit = el("circle", { cx: xs(p[1]), cy: ys(p[2]), r: 12, fill: "transparent" }, c.svg);
        hit.addEventListener("pointermove", (ev) => {
          const rr = c.svg.getBoundingClientRect();
          dot.setAttribute("r", 7);
          showTip(c, p[0], [{ name: "영업이익 변화", value: opts.xFmt(p[1]), color }, { name: "주가 변화", value: opts.yFmt(p[2]), color }],
            xs(p[1]) * rr.width / c.W, ev.clientY - rr.top);
        });
        hit.addEventListener("pointerleave", () => { dot.setAttribute("r", i === last ? 6 : 4.5); c.tip.style.display = "none"; });
      });
    };
    draw(); new ResizeObserver(debounce(draw)).observe(host);
  }

  function debounce(fn) { let t; return () => { clearTimeout(t); t = setTimeout(fn, 120); }; }
  window.Charts = { line, bar, scatter, css, fmtNum };
})();
