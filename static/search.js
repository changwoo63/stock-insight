(function () {
  let index = null;
  const load = () => index || (index = fetch((window.SITE_ROOT || "") + "/static/search-index.json").then((r) => r.json()));
  const norm = (s) => s.toLowerCase().replace(/\s/g, "");
  function bind(inputId, listId) {
    const input = document.getElementById(inputId), list = document.getElementById(listId);
    if (!input) return;
    let sel = -1, items = [];
    const render = () => {
      list.replaceChildren();
      items.forEach(([code, name, mkt], i) => {
        const li = document.createElement("li"), a = document.createElement("a");
        a.href = `${window.SITE_ROOT || ""}/stock/${code}/`; if (i === sel) a.className = "on";
        const s = document.createElement("span"); s.textContent = `${code} · ${mkt}`;
        a.append(document.createTextNode(name), s); li.appendChild(a); list.appendChild(li);
      });
    };
    input.addEventListener("focus", load);
    input.addEventListener("input", async () => {
      const q = norm(input.value);
      if (!q) { items = []; render(); return; }
      const idx = await load();
      const starts = idx.filter((r) => norm(r[1]).startsWith(q) || r[0].startsWith(q));
      const has = idx.filter((r) => !starts.includes(r) && norm(r[1]).includes(q));
      items = starts.concat(has).slice(0, 10); sel = items.length ? 0 : -1; render();
    });
    input.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") { sel = Math.min(sel + 1, items.length - 1); render(); e.preventDefault(); }
      else if (e.key === "ArrowUp") { sel = Math.max(sel - 1, 0); render(); e.preventDefault(); }
      else if (e.key === "Enter" && items[sel]) location.href = `${window.SITE_ROOT || ""}/stock/${items[sel][0]}/`;
      else if (e.key === "Escape") { items = []; render(); }
    });
    document.addEventListener("click", (e) => { if (!list.contains(e.target) && e.target !== input) { items = []; render(); } });
  }
  bind("q", "q-results");
  bind("q2", "q2-results");
})();
