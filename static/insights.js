(function () {
  const D = JSON.parse(document.getElementById("chart-data").textContent);
  const { bar, css } = window.Charts;
  for (const id in D) {
    const host = document.getElementById(id);
    if (!host || !D[id]) continue;
    bar(host, {
      labels: D[id].map((g, i) => ["1", "2", "3", "4", "5"][i] + "그룹"),
      tipTitle: (i) => D[id][i].label,
      values: D[id].map((g) => g.median_ret * 100),
      name: "주가 중앙값",
      fmt: (v) => (v > 0 ? "+" : "") + v.toFixed(1) + "%",
      axisFmt: (v) => v.toFixed(0) + "%",
      // 한국 증시 관례: 상승 빨강, 하락 파랑 (부호 라벨을 함께 표시)
      color: (v) => (v >= 0 ? css("--bad") : css("--s1")),
      valueLabels: true,
    });
  }
})();
