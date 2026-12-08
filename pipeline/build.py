"""분석 결과 → 정적 사이트(dist/) + 네이버 블로그 초안(blog_drafts/)

    python -m pipeline.build
"""
import datetime as dt
import glob
import json
import os
import shutil
import sys

from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import config  # noqa: E402
from pipeline import analyze as an  # noqa: E402
from pipeline import blog  # noqa: E402


def load_records():
    recs = []
    for path in sorted(glob.glob(os.path.join(config.DATA_DIR, "companies", "*.json"))):
        with open(path, encoding="utf-8") as f:
            recs.append(json.load(f))
    return recs


def chart_payload(a):
    """페이지에 심는 차트 데이터 (용량을 줄이려고 숫자를 반올림)."""
    r = lambda v, n=0: None if v is None else round(v, n)  # noqa: E731
    return {
        "price": [[d, r(p)] for d, p in a["price_weekly"]],
        "band": [[b["d"], r(b["p"]), r(b["lo"]), r(b["mid"]), r(b["hi"])] for b in a["band"]] if a["band"] else None,
        "bandPer": [round(x, 1) for x in a["metrics"]["per_range"]] if a["metrics"].get("per_range") else None,
        "annual": a["annual"],
        "indexed": [[p["key"], r(p["pi"], 1), r(p["fi"], 1)] for p in a["corr"]["indexed"]],
        "indexedMetric": a["corr"]["indexed_metric"],
        "scatter": [[p["key"], round(p["fg"] * 100, 1), round(p["pg"] * 100, 1)] for p in a["corr"]["points"]],
    }


def main():
    recs = load_records()
    if not recs:
        sys.exit("data/companies 가 비어 있어요. 먼저 python -m pipeline.fetch 를 실행하세요.")
    analyses, ok_recs = [], []
    for rec in recs:
        try:
            analyses.append(an.analyze(rec))
            ok_recs.append(rec)
        except Exception as e:  # noqa: BLE001  한 종목 오류로 전체가 멈추지 않게
            print(f"  analyze fail {rec.get('code')}: {e}")
    study = an.market_study(ok_recs, analyses)
    today = dt.date.today().isoformat()

    env = Environment(loader=FileSystemLoader(os.path.join(ROOT, "templates")),
                      autoescape=select_autoescape(["html", "xml"]))
    env.filters.update(won=an.won, pct=an.pct, times=an.times,
                       comma=lambda v: "-" if v is None else f"{v:,.0f}")
    env.globals.update(cfg=config, today=today, year=dt.date.today().year, root=config.ROOT_PATH)

    dist = config.DIST_DIR
    shutil.rmtree(dist, ignore_errors=True)
    os.makedirs(os.path.join(dist, "stock"))
    shutil.copytree(os.path.join(ROOT, "static"), os.path.join(dist, "static"))

    def write(rel, html):
        path = os.path.join(dist, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)

    # 종목 페이지
    by_mcap = sorted(analyses, key=lambda a: a["metrics"].get("mcap") or 0, reverse=True)
    rank = {a["code"]: i + 1 for i, a in enumerate(by_mcap)}
    tpl = env.get_template("stock.html")
    for a in analyses:
        peers = [p for p in by_mcap if p["market"] == a["market"] and p["code"] != a["code"]]
        i = rank[a["code"]]
        near = peers[max(0, i - 4): i + 3][:6]
        write(f"stock/{a['code']}/index.html",
              tpl.render(a=a, m=a["metrics"], chart=chart_payload(a), near=near,
                         mcap_rank=rank[a["code"]], path=f"/stock/{a['code']}/"))

    # 검색용 목록
    index = [[a["code"], a["name"], a["market"]] for a in by_mcap]
    write("static/search-index.json", json.dumps(index, ensure_ascii=False, separators=(",", ":")))

    # 홈 랭킹 (추천이 아니라 '조건 검색 결과')
    big = [a for a in by_mcap if (a["metrics"].get("mcap") or 0) >= 3e11]  # 시총 3천억 이상
    def pick(key, cond, reverse=True, n=10):
        return sorted([a for a in big if cond(a["metrics"])], key=lambda a: a["metrics"][key], reverse=reverse)[:n]
    lists = [
        {"title": "시가총액 상위", "desc": "한국 증시를 대표하는 큰 회사들", "items": by_mcap[:10], "col": "mcap"},
        {"title": "돈을 잘 버는데 PER이 낮은 회사", "desc": "ROE 15% 이상 + PER 10배 이하 (시총 3천억↑)",
         "items": pick("roe", lambda m: (m.get("roe") or 0) >= .15 and m.get("per") and m["per"] <= 10), "col": "roe"},
        {"title": "영업이익이 가장 많이 늘어난 회사", "desc": "최근 4분기 영업이익, 1년 전 대비",
         "items": pick("op_growth", lambda m: m.get("op_growth") is not None and (m.get("op_ttm") or 0) > 0), "col": "op_growth"},
        {"title": "역사적으로 PER이 낮은 구간", "desc": "현재 PER이 지난 5년 중 하위 10% 이내",
         "items": pick("per_pctile", lambda m: m.get("per_pctile") is not None and m["per_pctile"] <= .1, reverse=False), "col": "per_pctile"},
    ]
    write("index.html", env.get_template("index.html").render(lists=lists, study=study, n=len(analyses), path="/"))
    write("insights/index.html", env.get_template("insights.html").render(study=study, path="/insights/"))
    for page in ("guide", "about", "privacy"):
        write(f"{page}/index.html", env.get_template(f"{page}.html").render(path=f"/{page}/"))
    write("404.html", env.get_template("404.html").render(path="/404.html"))

    # SEO 파일
    urls = ["/", "/insights/", "/guide/", "/about/"] + [f"/stock/{a['code']}/" for a in by_mcap]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sm += [f"<url><loc>{config.BASE_URL}{u}</loc><lastmod>{today}</lastmod></url>" for u in urls]
    sm.append("</urlset>")
    write("sitemap.xml", "\n".join(sm))
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {config.BASE_URL}/sitemap.xml\n")
    if config.ADSENSE_CLIENT:
        pub = config.ADSENSE_CLIENT.replace("ca-", "")
        write("ads.txt", f"google.com, {pub}, DIRECT, f08c47fec0942fa0\n")
    if os.environ.get("CUSTOM_DOMAIN"):
        write("CNAME", os.environ["CUSTOM_DOMAIN"] + "\n")

    # 네이버 블로그 초안
    blog.write_drafts(analyses, by_mcap, study, config.BLOG_DIR)
    print(f"[build] {len(analyses)}개 종목 페이지 → {dist}")


if __name__ == "__main__":
    main()
