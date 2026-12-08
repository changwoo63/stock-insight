"""펀더멘탈 지표 계산 + 주가와의 관계 분석 + 초보자용 해설 문장 생성."""
import bisect
import datetime as dt
import math
from statistics import median

FIN_INDUSTRY = ("64", "65", "66")  # 금융·보험업 (KSIC)


# ── 숫자 표현 ───────────────────────────────────────────────────
def won(v):
    """원 단위 → '1.2조 원' / '3,400억 원'"""
    if v is None:
        return "-"
    a = abs(v)
    sign = "-" if v < 0 else ""
    if a >= 1e12:
        return f"{sign}{a / 1e12:,.1f}조 원"
    if a >= 1e8:
        return f"{sign}{a / 1e8:,.0f}억 원"
    return f"{sign}{a / 1e4:,.0f}만 원"


def pct(v, digits=1, signed=False):
    if v is None:
        return "-"
    return f"{v * 100:+.{digits}f}%" if signed else f"{v * 100:.{digits}f}%"


def times(v):
    return "-" if v is None else f"{v:.1f}배"


# ── 통계 도우미 ─────────────────────────────────────────────────
def percentile_rank(values, x):
    """x 가 values 중 하위 몇 %인지 (0~1)."""
    if not values:
        return None
    s = sorted(values)
    return bisect.bisect_left(s, x) / len(s)


def quantile(values, q):
    s = sorted(values)
    if not s:
        return None
    k = (len(s) - 1) * q
    f, c = math.floor(k), math.ceil(k)
    return s[f] if f == c else s[f] + (s[c] - s[f]) * (k - f)


def _ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2
        i = j + 1
    return r


def pearson(x, y):
    n = len(x)
    if n < 3:
        return None
    mx, my = sum(x) / n, sum(y) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return None if sx == 0 or sy == 0 else sxy / (sx * sy)


def spearman(x, y):
    return pearson(_ranks(x), _ranks(y))


# ── 분기 데이터 만들기 ─────────────────────────────────────────
def quarter_end(y, q):
    return dt.date(y, q * 3, 31 if q in (1, 4) else 30)


def build_quarters(reports):
    """누적 실적(보고서) → 분기별 실적 + TTM(최근 4분기 합)."""
    keys = sorted(reports)
    rows = []
    for k in keys:
        y, q = int(k[:4]), int(k[-1])
        rep = reports[k]
        prev = reports.get(f"{y}Q{q - 1}") if q > 1 else None
        row = {"key": k, "year": y, "q": q, "end": quarter_end(y, q)}
        for f in ("revenue", "op", "ni"):
            cum = rep.get(f + "_cum")
            if q == 1:
                row[f] = cum
            elif cum is not None and prev and prev.get(f + "_cum") is not None:
                row[f] = cum - prev[f + "_cum"]
            else:
                row[f] = None
        for f in ("assets", "liabilities", "equity"):
            row[f] = rep.get(f)
        filed = rep.get("filed")
        row["filed"] = (dt.date.fromisoformat(filed) if filed
                        else row["end"] + dt.timedelta(days=90 if q == 4 else 45))
        rows.append(row)

    # 연속된 분기만 TTM 계산
    idx = {r["key"]: i for i, r in enumerate(rows)}
    for r in rows:
        chain = []
        y, q = r["year"], r["q"]
        for _ in range(4):
            i = idx.get(f"{y}Q{q}")
            if i is None:
                break
            chain.append(rows[i])
            y, q = (y, q - 1) if q > 1 else (y - 1, 4)
        for f in ("revenue", "op", "ni"):
            vals = [c[f] for c in chain]
            r[f + "_ttm"] = sum(vals) if len(vals) == 4 and None not in vals else None
    return rows


def _price_on(prices, dates, day):
    """day 당일 또는 그 이후 첫 거래일 종가."""
    i = bisect.bisect_left(dates, day.isoformat())
    return (dates[i], prices[i][1]) if i < len(prices) else (None, None)


def _price_before(prices, dates, day):
    i = bisect.bisect_right(dates, day.isoformat()) - 1
    return (dates[i], prices[i][1]) if i >= 0 else (None, None)


def weekly(prices):
    out, last_week = [], None
    for p in prices:
        wk = dt.date.fromisoformat(p[0]).isocalendar()[:2]
        if wk == last_week:
            out[-1] = p
        else:
            out.append(p)
            last_week = wk
    return out


# ── 종목 분석 ─────────────────────────────────────────────────
def analyze(rec):
    prices = rec["prices"]
    dates = [p[0] for p in prices]
    shares = rec.get("shares")
    qs = build_quarters(rec["reports"])
    is_fin = rec.get("induty_code", "").startswith(FIN_INDUSTRY)
    last_px = prices[-1][1]
    last_date = dt.date.fromisoformat(prices[-1][0])

    # 공시일 기준으로 '그 시점에 알 수 있었던' 최신 실적
    known = sorted([q for q in qs if q["ni_ttm"] is not None], key=lambda q: q["filed"])
    known_dates = [q["filed"].isoformat() for q in known]

    def known_at(day):
        i = bisect.bisect_right(known_dates, day) - 1
        return known[i] if i >= 0 else None

    # 주간 주가 + PER/PBR 히스토리
    wk = weekly(prices)
    series = []
    for d, close, _vol in wk:
        k = known_at(d)
        eps = k["ni_ttm"] / shares if (k and shares) else None
        bps = k["equity"] / shares if (k and shares and k.get("equity")) else None
        series.append({
            "d": d, "p": close,
            "eps": eps,
            "per": close / eps if eps and eps > 0 else None,
            "pbr": close / bps if bps and bps > 0 else None,
        })
    per_hist = [s["per"] for s in series if s["per"] and s["per"] < 300]
    pbr_hist = [s["pbr"] for s in series if s["pbr"]]

    latest = known[-1] if known else None
    year_ago = None
    if latest:
        y, q = latest["year"] - 1, latest["q"]
        year_ago = next((x for x in qs if x["year"] == y and x["q"] == q), None)

    m = {"price": last_px, "price_date": prices[-1][0], "shares": shares,
         "mcap": last_px * shares if shares else None}
    if latest and shares:
        eps = latest["ni_ttm"] / shares
        bps = latest["equity"] / shares if latest.get("equity") else None
        m.update({
            "period": latest["key"], "eps": eps, "bps": bps,
            "per": last_px / eps if eps > 0 else None,
            "pbr": last_px / bps if bps and bps > 0 else None,
        })
    if latest:
        eq_avg = latest.get("equity")
        if year_ago and year_ago.get("equity") and eq_avg:
            eq_avg = (eq_avg + year_ago["equity"]) / 2
        m["revenue_ttm"] = latest["revenue_ttm"]
        m["op_ttm"] = latest["op_ttm"]
        m["ni_ttm"] = latest["ni_ttm"]
        m["roe"] = latest["ni_ttm"] / eq_avg if eq_avg and eq_avg > 0 else None
        m["op_margin"] = (latest["op_ttm"] / latest["revenue_ttm"]
                          if latest["op_ttm"] is not None and latest["revenue_ttm"] else None)
        m["debt_ratio"] = (latest["liabilities"] / latest["equity"]
                           if latest.get("liabilities") is not None and latest.get("equity") and latest["equity"] > 0 else None)
        if year_ago:
            m["rev_growth"] = _growth(latest["revenue_ttm"], year_ago.get("revenue_ttm"))
            m["op_growth"] = _growth(latest["op_ttm"], year_ago.get("op_ttm"))
            m["ni_growth"] = _growth(latest["ni_ttm"], year_ago.get("ni_ttm"))
    m["per_pctile"] = percentile_rank(per_hist, m["per"]) if m.get("per") and len(per_hist) >= 52 else None
    m["pbr_pctile"] = percentile_rank(pbr_hist, m["pbr"]) if m.get("pbr") and len(pbr_hist) >= 52 else None
    m["per_range"] = ([quantile(per_hist, .1), quantile(per_hist, .5), quantile(per_hist, .9)]
                      if len(per_hist) >= 52 else None)

    _, px_1y = _price_before(prices, dates, last_date - dt.timedelta(days=365))
    m["ret_1y"] = last_px / px_1y - 1 if px_1y else None
    last_year = [p[1] for p in prices if p[0] >= (last_date - dt.timedelta(days=365)).isoformat()]
    m["high_52w"], m["low_52w"] = max(last_year), min(last_year)

    corr = correlation(qs, prices, dates)
    band = None
    if m["per_range"]:
        lo, mid, hi = m["per_range"]
        band = [{"d": s["d"], "p": s["p"],
                 "lo": s["eps"] * lo if s["eps"] and s["eps"] > 0 else None,
                 "mid": s["eps"] * mid if s["eps"] and s["eps"] > 0 else None,
                 "hi": s["eps"] * hi if s["eps"] and s["eps"] > 0 else None} for s in series]

    result = {
        "code": rec["code"], "name": rec["name"], "market": rec["market"],
        "is_fin": is_fin, "updated": rec.get("updated"),
        "consolidated": bool(latest and rec["reports"][latest["key"]].get("consolidated")),
        "metrics": m,
        "price_weekly": [[s["d"], s["p"]] for s in series],
        "band": band,
        "quarters": [{k: (v.isoformat() if isinstance(v, dt.date) else v) for k, v in q.items()}
                     for q in qs[-12:]],
        "annual": annual(qs),
        "corr": corr,
    }
    result["scores"] = scores(result)
    result["insights"] = insights(result)
    return result


def _growth(now, before):
    if now is None or before is None or before <= 0:
        return None
    return now / before - 1


def annual(qs):
    out = []
    for q in qs:
        if q["q"] == 4 and q["revenue_ttm"] is not None:
            out.append({"year": q["year"], "revenue": q["revenue_ttm"], "op": q["op_ttm"],
                        "ni": q["ni_ttm"],
                        "roe": q["ni_ttm"] / q["equity"] if q.get("equity") and q["equity"] > 0 else None,
                        "debt_ratio": (q["liabilities"] / q["equity"]
                                       if q.get("liabilities") is not None and q.get("equity") and q["equity"] > 0 else None)})
    return out[-5:]


def correlation(qs, prices, dates):
    """공시일 기준 분기별: (1년간 영업이익 변화율, 같은 기간 주가 변화율) → 순위상관.

    영업이익이 적자↔흑자를 오가면 변화율이 무의미하므로 이전 값이 양수인 경우만 사용."""
    pts, idx_pts = [], []
    by_key = {q["key"]: q for q in qs}
    metric = "op_ttm"
    usable = [q for q in qs if q.get(metric) is not None]
    if usable and min(q[metric] for q in usable) <= 0:
        metric = "revenue_ttm"  # 적자 구간이 있으면 지수 그래프는 매출로
    for q in qs:
        if q.get("op_ttm") is None:
            continue
        _, px = _price_on(prices, dates, q["filed"])
        if px is None:
            continue
        if q.get(metric) is not None:
            idx_pts.append({"key": q["key"], "d": q["filed"].isoformat(), "p": px, "f": q[metric]})
        prev = by_key.get(f"{q['year'] - 1}Q{q['q']}")
        if not prev or prev.get("op_ttm") is None or prev["op_ttm"] <= 0:
            continue
        _, ppx = _price_on(prices, dates, prev["filed"])
        if not ppx:
            continue
        pts.append({"key": q["key"], "fg": q["op_ttm"] / prev["op_ttm"] - 1, "pg": px / ppx - 1})

    r = spearman([p["fg"] for p in pts], [p["pg"] for p in pts]) if len(pts) >= 6 else None
    if idx_pts:
        f0 = idx_pts[0]["f"]
        p0 = idx_pts[0]["p"]
        for p in idx_pts:
            p["pi"] = p["p"] / p0 * 100
            p["fi"] = p["f"] / f0 * 100 if f0 > 0 else None
    return {"r": r, "n": len(pts), "points": pts, "indexed": idx_pts,
            "indexed_metric": "영업이익" if metric == "op_ttm" else "매출",
            "strength": strength(r)}


def strength(r):
    if r is None:
        return None
    a = abs(r)
    word = "강한" if a >= 0.6 else "보통 수준의" if a >= 0.3 else "약한"
    direction = "같은 방향" if r > 0 else "반대 방향"
    return {"word": word, "dir": direction, "level": "strong" if a >= 0.6 else "mid" if a >= 0.3 else "weak"}


# ── 점수표 ──────────────────────────────────────────────────────
def scores(a):
    m = a["metrics"]
    out = []

    def add(title, status, value, note):
        out.append({"title": title, "status": status, "value": value, "note": note})

    g = m.get("rev_growth")
    if g is None:
        add("성장성", "na", "-", "비교할 1년 전 실적이 부족해요.")
    else:
        add("성장성", "good" if g >= 0.1 else "warn" if g >= 0 else "bad", pct(g, signed=True),
            "최근 4분기 매출이 1년 전보다 얼마나 늘었는지")

    roe = m.get("roe")
    if roe is None:
        add("수익성", "na", "-", "자본 또는 이익 데이터가 부족해요.")
    else:
        add("수익성", "good" if roe >= 0.10 else "warn" if roe >= 0.05 else "bad", pct(roe),
            "ROE: 주주 돈 100원으로 1년에 몇 원을 벌었는지")

    dr = m.get("debt_ratio")
    if a["is_fin"]:
        add("안정성", "na", pct(dr, 0) if dr else "-", "은행·보험·증권사는 예금 등이 부채로 잡혀 부채비율로 판단하지 않아요.")
    elif dr is None:
        add("안정성", "na", "-", "재무상태표 데이터가 부족해요.")
    else:
        add("안정성", "good" if dr <= 1.0 else "warn" if dr <= 2.0 else "bad", pct(dr, 0),
            "부채비율: 자기자본 대비 빚. 100% 이하면 무난한 편")

    if m.get("eps") is not None and m["eps"] <= 0:
        add("밸류에이션", "bad", "적자", "최근 4분기 순이익이 적자라 PER을 계산할 수 없어요.")
    elif m.get("per_pctile") is None:
        add("밸류에이션", "na", times(m.get("per")), "과거와 비교할 PER 기록이 부족해요.")
    else:
        p = m["per_pctile"]
        add("밸류에이션", "good" if p <= 0.3 else "warn" if p <= 0.7 else "bad", times(m["per"]),
            ("지난 5년 중 가장 낮은 PER 수준" if p < 0.01 else f"지난 5년 이 회사 PER 중 하위 {p * 100:.0f}% 위치"))
    return out


# ── 초보자용 해설 ───────────────────────────────────────────────
def insights(a):
    m, c, name = a["metrics"], a["corr"], a["name"]
    out = []
    if m.get("revenue_ttm"):
        s = f"최근 4분기 동안 매출 {won(m['revenue_ttm'])}"
        if m.get("rev_growth") is not None:
            s += f"을 올렸고, 1년 전보다 {abs(m['rev_growth']) * 100:.1f}% {'늘었어요' if m['rev_growth'] >= 0 else '줄었어요'}."
        else:
            s += "을 올렸어요."
        out.append(s)
    if m.get("op_margin") is not None:
        om = m["op_margin"]
        if om > 0:
            out.append(f"영업이익률은 {pct(om)}예요. 물건·서비스를 100원어치 팔면 본업에서 약 {om * 100:.0f}원을 남긴다는 뜻이에요.")
        else:
            out.append("최근 4분기 본업(영업)에서 적자를 냈어요. 적자 기업은 PER로 가치를 판단하기 어려우니 흑자 전환 시점을 지켜보세요.")
    if m.get("per") and m.get("per_range"):
        lo, mid, hi = m["per_range"]
        pos = m["per_pctile"]
        where = "싼 편" if pos <= 0.3 else "비싼 편" if pos >= 0.7 else "중간 정도"
        out.append(f"현재 PER은 {times(m['per'])}로, 이 회사의 지난 5년 PER(보통 {lo:.1f}~{hi:.1f}배, 중앙값 {mid:.1f}배)과 비교하면 {where}이에요. "
                   "다만 이익이 줄어들 것으로 예상되면 PER이 낮아도 싼 게 아닐 수 있어요.")
    if m.get("pbr"):
        if m["pbr"] < 1:
            out.append(f"PBR이 {m['pbr']:.2f}배로 1보다 낮아요. 장부상 순자산보다 싸게 거래된다는 뜻인데, ROE가 낮으면 시장이 그만큼 할인하는 경우가 많아요.")
        else:
            out.append(f"PBR은 {m['pbr']:.2f}배예요. 시장이 장부상 순자산보다 {m['pbr']:.1f}배 높게 평가하고 있어요.")
    if c["r"] is not None:
        s = c["strength"]
        out.append(f"지난 {c['n']}개 분기를 보면, {name}의 영업이익 증가율과 같은 기간 주가 상승률은 {s['word']} {s['dir']} 관계(순위상관 {c['r']:+.2f})를 보였어요. "
                   + ("실적이 좋아질 때 주가도 대체로 따라 움직인 종목이에요." if c["r"] >= 0.3 else
                      "주가가 실적보다 업황 기대감·수급 등 다른 요인에 더 크게 움직인 편이에요."))
    if m.get("ret_1y") is not None and m.get("op_growth") is not None:
        out.append(f"지난 1년 주가는 {pct(m['ret_1y'], signed=True)}, 같은 기간 영업이익(최근 4분기 합)은 {pct(m['op_growth'], signed=True)} 변했어요.")
    return out


# ── 시장 전체 분석 ─────────────────────────────────────────────
def market_study(recs, analyses):
    """1) 동행: 지난 1년 이익 변화 vs 지난 1년 주가  2) 선행: 1년 전 알려진 지표 → 이후 1년 주가."""
    rows_now, rows_lead = [], []
    for rec, a in zip(recs, analyses):
        m = a["metrics"]
        if m.get("ret_1y") is not None and m.get("op_growth") is not None:
            rows_now.append((m["op_growth"], m["ret_1y"]))
        # 1년 전 시점에 공시돼 있던 실적 기준
        prices = rec["prices"]
        dates = [p[0] for p in prices]
        last = dt.date.fromisoformat(prices[-1][0])
        t0 = last - dt.timedelta(days=365)
        _, p0 = _price_before(prices, dates, t0)
        qs = build_quarters(rec["reports"])
        known = [q for q in qs if q["filed"] <= t0 and q["op_ttm"] is not None and q["ni_ttm"] is not None]
        if not p0 or not known or not rec.get("shares"):
            continue
        k = known[-1]
        prev = next((q for q in qs if q["year"] == k["year"] - 1 and q["q"] == k["q"]), None)
        g = _growth(k["op_ttm"], prev["op_ttm"]) if prev else None
        eps = k["ni_ttm"] / rec["shares"]
        per = p0 / eps if eps > 0 else None
        roe = k["ni_ttm"] / k["equity"] if k.get("equity") and k["equity"] > 0 else None
        rows_lead.append({"g": g, "per": per, "roe": roe, "ret": prices[-1][1] / p0 - 1})

    def quintiles(pairs, labels):
        pairs = sorted([p for p in pairs if p[0] is not None], key=lambda p: p[0])
        n = len(pairs)
        if n < 25:
            return None
        out = []
        for i in range(5):
            chunk = pairs[i * n // 5:(i + 1) * n // 5]
            out.append({"label": labels[i], "n": len(chunk),
                        "median_ret": median([c[1] for c in chunk]),
                        "win": sum(1 for c in chunk if c[1] > 0) / len(chunk),
                        "range": [chunk[0][0], chunk[-1][0]]})
        return out

    g_labels = ["이익 감소 최대 20%", "하위 20~40%", "중간 20%", "상위 20~40%", "이익 증가 최대 20%"]
    return {
        "n_now": len(rows_now), "n_lead": len(rows_lead),
        "now_by_growth": quintiles(rows_now, g_labels),
        "lead_by_growth": quintiles([(r["g"], r["ret"]) for r in rows_lead], g_labels),
        "lead_by_per": quintiles([(r["per"], r["ret"]) for r in rows_lead],
                                 ["PER 최저 20%", "20~40%", "중간 20%", "60~80%", "PER 최고 20%"]),
        "lead_by_roe": quintiles([(r["roe"], r["ret"]) for r in rows_lead],
                                 ["ROE 최저 20%", "20~40%", "중간 20%", "60~80%", "ROE 최고 20%"]),
        "corr_now": spearman(*zip(*rows_now)) if len(rows_now) >= 25 else None,
    }
