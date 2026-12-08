"""네이버 블로그 '계획있는 바이더딥'에 올릴 글 초안.

네이버 블로그 에디터는 외부 스크립트·iframe 을 막기 때문에, 블로그 글은 '요약 + 사이트 링크' 형태로 씁니다.
링크에 utm 파라미터를 붙여 블로그에서 얼마나 유입됐는지 애널리틱스로 볼 수 있게 했습니다.
초안 그대로 대량 게시하면 저품질(유사문서)로 판정될 수 있으니, 본인 의견을 한두 문단 꼭 덧붙이세요.
"""
import datetime as dt
import os

import config
from pipeline.analyze import pct, times, won

STATUS_WORD = {"good": "좋음", "warn": "보통", "bad": "주의", "na": "판단 보류"}


def link(path, campaign):
    return f"{config.BASE_URL}{path}?utm_source=naver_blog&utm_medium=post&utm_campaign={campaign}"


def stock_post(a):
    m = a["metrics"]
    name, code = a["name"], a["code"]
    lines = [
        f"[제목] {name}({code}) 주가와 실적, 지금 PER은 비싼 편일까? | {dt.date.today():%Y.%m.%d} 기준",
        "",
        f"안녕하세요, {config.BLOG_NAME}입니다.",
        f"오늘은 {name}의 실적과 주가를 숫자로 쉽게 정리해 볼게요.",
        "",
        "■ 한눈에 보기",
        f"· 주가 {m['price']:,.0f}원 / 시가총액 {won(m.get('mcap'))}",
        f"· PER {times(m.get('per'))} · PBR {times(m.get('pbr'))} · ROE {pct(m.get('roe'))}",
        f"· 최근 4분기 매출 {won(m.get('revenue_ttm'))} ({pct(m.get('rev_growth'), signed=True)}) · 영업이익 {won(m.get('op_ttm'))} ({pct(m.get('op_growth'), signed=True)})",
        "",
        "■ 4가지 체크",
    ]
    lines += [f"· {s['title']}: {STATUS_WORD[s['status']]} ({s['value']}) — {s['note']}" for s in a["scores"]]
    lines += ["", "■ 초보자를 위한 해설"]
    lines += [f"{i}. {t}" for i, t in enumerate(a["insights"], 1)]
    lines += [
        "",
        "✍️ (여기에 바이더딥의 생각을 2~3문장 덧붙여 주세요: 왜 이 회사를 봤는지, 앞으로 볼 포인트 등)",
        "",
        f"👉 PER 밴드 차트, 실적-주가 상관관계 그래프는 여기서 볼 수 있어요:",
        link(f"/stock/{code}/", f"stock_{code}"),
        "",
        "※ 이 글은 공시 데이터를 정리한 정보이며 투자 권유가 아닙니다. 투자 판단과 책임은 본인에게 있어요.",
        "",
        f"#{name} #{name}주가 #{name}실적 #PER #PBR #ROE #주식공부 #주식초보 #{config.BLOG_NAME.replace(' ', '')}",
    ]
    return "\n".join(lines)


def weekly_post(by_mcap, study):
    d = dt.date.today()
    lines = [f"[제목] 실적이 좋아지면 주가도 오를까? 숫자로 본 이번 주 한국 증시 | {d:%Y.%m.%d}", "",
             f"안녕하세요, {config.BLOG_NAME}입니다.", ""]
    q = study.get("lead_by_growth")
    if q:
        lines += ["■ 1년 전 '이익이 많이 늘었던' 회사들, 그 뒤 1년 주가는?",
                  f"상장사 {study['n_lead']}곳을 1년 전 공시된 영업이익 증가율로 5개 그룹으로 나눠 봤어요."]
        lines += [f"· {g['label']}: 이후 1년 주가 중앙값 {pct(g['median_ret'], signed=True)}, 오른 종목 비율 {pct(g['win'], 0)}" for g in q]
        lines.append("")
    q = study.get("lead_by_per")
    if q:
        lines += ["■ PER이 낮았던 회사 vs 높았던 회사"]
        lines += [f"· {g['label']}: 이후 1년 주가 중앙값 {pct(g['median_ret'], signed=True)}" for g in q]
        lines.append("")
    lines += ["■ 시가총액 상위 10개 회사 현황"]
    for a in by_mcap[:10]:
        m = a["metrics"]
        lines.append(f"· {a['name']}: PER {times(m.get('per'))}, 1년 주가 {pct(m.get('ret_1y'), signed=True)}, 영업이익 {pct(m.get('op_growth'), signed=True)}")
    lines += ["", "✍️ (이번 주 시장에 대한 바이더딥의 생각)", "",
              "👉 전체 분석과 그래프:", link("/insights/", f"weekly_{d:%Y%m%d}"), "",
              "※ 과거 통계이며 미래 수익을 보장하지 않습니다. 투자 권유가 아닙니다.", "",
              "#주식공부 #주식초보 #PER #가치투자 #실적주 #재무제표 #주식분석"]
    return "\n".join(lines)


def write_drafts(analyses, by_mcap, study, out_dir, top=30):
    os.makedirs(out_dir, exist_ok=True)
    for f in os.listdir(out_dir):
        if f.endswith(".txt"):
            os.remove(os.path.join(out_dir, f))
    with open(os.path.join(out_dir, "00_weekly.txt"), "w", encoding="utf-8") as f:
        f.write(weekly_post(by_mcap, study))
    for i, a in enumerate(by_mcap[:top], 1):
        with open(os.path.join(out_dir, f"{i:02d}_{a['code']}_{a['name']}.txt"), "w", encoding="utf-8") as f:
            f.write(stock_post(a))
