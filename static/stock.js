(function () {
  const D = JSON.parse(document.getElementById("chart-data").textContent);
  const { line, bar, scatter, css, fmtNum } = window.Charts;
  const won = (v) => Math.round(v).toLocaleString("ko-KR") + "원";
  const pctf = (v) => (v > 0 ? "+" : "") + v.toFixed(0) + "%";
  const $ = (id) => document.getElementById(id);

  line($("c-price"), {
    x: D.price.map((p) => p[0]),
    series: [{ name: "주가", values: D.price.map((p) => p[1]), color: css("--s1"), tipFmt: won }],
  });

  if (D.band && $("c-band")) {
    const ink = css("--ink-2");
    const [lo, mid, hi] = D.bandPer;
    line($("c-band"), {
      x: D.band.map((b) => b[0]), endPad: 70, legend: true,
      series: [
        { name: "주가", values: D.band.map((b) => b[1]), color: css("--s1"), tipFmt: won },
        { name: `PER ${hi}배 (과거 상단)`, values: D.band.map((b) => b[4]), color: ink, dash: "2 3", width: 1.5, endLabel: `${hi}배`, tipFmt: won },
        { name: `PER ${mid}배 (중앙값)`, values: D.band.map((b) => b[3]), color: ink, dash: "6 4", width: 1.5, endLabel: `${mid}배`, tipFmt: won },
        { name: `PER ${lo}배 (과거 하단)`, values: D.band.map((b) => b[2]), color: ink, dash: "1 0", width: 1, endLabel: `${lo}배`, tipFmt: won },
      ],
    });
  }

  if (D.indexed.length) {
    const hasF = D.indexed.some((p) => p[2] != null);
    const series = [{ name: "주가", values: D.indexed.map((p) => p[1]), color: css("--s1"), points: true, endLabel: "주가", tipFmt: (v) => v.toFixed(0) }];
    if (hasF) series.push({ name: D.indexedMetric, values: D.indexed.map((p) => p[2]), color: css("--s2"), points: true, endLabel: D.indexedMetric, tipFmt: (v) => v.toFixed(0) });
    line($("c-indexed"), { x: D.indexed.map((p) => p[0]), series, legend: true, endPad: 56, yFmt: (v) => v.toFixed(0) });
  }

  scatter($("c-scatter"), { points: D.scatter, xFmt: pctf, yFmt: pctf });

  const yrs = D.annual.map((y) => String(y.year));
  const signColor = (v) => (v < 0 ? css("--neg") : css("--s1"));
  bar($("c-rev"), { labels: yrs, values: D.annual.map((y) => y.revenue), name: "매출액", color: signColor });
  bar($("c-op"), { labels: yrs, values: D.annual.map((y) => y.op), name: "영업이익", color: signColor });
  bar($("c-roe"), {
    labels: yrs, values: D.annual.map((y) => (y.roe == null ? null : y.roe * 100)), name: "ROE",
    fmt: (v) => v.toFixed(1) + "%", axisFmt: (v) => v.toFixed(0) + "%", color: signColor,
  });
})();
