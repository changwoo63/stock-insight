"""데이터 수집: DART 재무제표 + 일별 주가 → data/companies/{종목코드}.json

사용법:
    python -m pipeline.fetch                # config.UNIVERSE 전체
    python -m pipeline.fetch --limit 20     # 테스트용 일부만
    python -m pipeline.fetch --codes 005930,000660
"""
import argparse
import datetime as dt
import json
import os
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config  # noqa: E402
from pipeline.sources import naver_price  # noqa: E402
from pipeline.sources.dart import REPORTS, Dart, parse_shares, to_num  # noqa: E402

EXCLUDE_WORDS = ("스팩", "기업인수목적", "리츠", "REIT", "인프라투융자", "선박투자")
MARKETS = {"Y": "KOSPI", "K": "KOSDAQ"}

# DART 계정명 → 내부 키. 금융사는 '매출액' 대신 '영업수익'을 씁니다.
ACCOUNT_KEYS = {
    "매출액": "revenue", "수익(매출액)": "revenue", "영업수익": "revenue", "매출": "revenue",
    "영업이익": "op", "당기순이익": "ni", "분기순이익": "ni", "반기순이익": "ni",
    "자산총계": "assets", "부채총계": "liabilities", "자본총계": "equity",
}
FLOW_KEYS = {"revenue", "op", "ni"}


def norm_account(name):
    return name.replace(" ", "").replace("(손실)", "").replace("(손익)", "")


def extract_report(rows):
    """한 보고서의 주요계정 행들 → {revenue_cum, op_cum, ni_cum, assets, liabilities, equity, filed}.
    연결(CFS)을 우선하고 없으면 별도(OFS)."""
    by_fs = {"CFS": {}, "OFS": {}}
    filed = None
    for r in rows:
        key = ACCOUNT_KEYS.get(norm_account(r.get("account_nm", "")))
        fs = r.get("fs_div", "OFS")
        if not key or fs not in by_fs or key in by_fs[fs]:
            continue
        if key in FLOW_KEYS:
            val = to_num(r.get("thstrm_add_amount"))
            if val is None:
                val = to_num(r.get("thstrm_amount"))
            key += "_cum"
        else:
            val = to_num(r.get("thstrm_amount"))
        if val is not None:
            by_fs[fs][key] = val
        rc = r.get("rcept_no", "")
        if len(rc) >= 8 and not filed:
            filed = f"{rc[:4]}-{rc[4:6]}-{rc[6:8]}"
    out = by_fs["CFS"] if by_fs["CFS"] else by_fs["OFS"]
    if not out:
        return None
    out["consolidated"] = bool(by_fs["CFS"])
    out["filed"] = filed
    return out


def in_universe(c):
    if not c["stock_code"].endswith("0"):  # 우선주(…5, …7, …K 등) 제외
        return False
    return not any(w in c["name"] for w in EXCLUDE_WORDS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--codes", default="")
    ap.add_argument("--refresh-recent", action="store_true", default=True,
                    help="최근 4개 보고서는 새 공시가 있을 수 있으니 다시 조회")
    args = ap.parse_args()

    raw = os.path.join(config.DATA_DIR, "raw")
    out_dir = os.path.join(config.DATA_DIR, "companies")
    os.makedirs(out_dir, exist_ok=True)
    dart = Dart(config.DART_API_KEY, raw)
    http = requests.Session()

    corps = dart.corp_codes(refresh=True)
    wanted = args.codes or (config.UNIVERSE if config.UNIVERSE != "ALL" else "")
    if wanted:
        codes = {c.strip() for c in wanted.split(",") if c.strip()}
        corps = [c for c in corps if c["stock_code"] in codes]
    else:
        corps = [c for c in corps if in_universe(c)]
    if args.limit:
        corps = corps[: args.limit]
    print(f"[universe] {len(corps)}개 종목", flush=True)

    # 1) 주가 — 최근 거래가 없는 종목(상장폐지 등)은 여기서 걸러짐
    today = dt.date.today()
    alive, prices = [], {}
    for i, c in enumerate(corps):
        try:
            name, rows = naver_price.fetch(c["stock_code"], config.PRICE_DAYS, http)
        except Exception as e:  # noqa: BLE001
            print(f"  price fail {c['stock_code']}: {e}")
            continue
        if not rows or (today - dt.date.fromisoformat(rows[-1][0])).days > 20:
            continue
        prices[c["stock_code"]] = rows
        alive.append(c)
        if i % 200 == 0:
            print(f"  price {i}/{len(corps)}", flush=True)
    print(f"[price] 거래 중 {len(alive)}개", flush=True)

    # 2) 기업개황 (시장·업종)
    info = {}
    for c in alive:
        try:
            info[c["corp_code"]] = dart.company(c["corp_code"])
        except Exception as e:  # noqa: BLE001
            print(f"  company fail {c['stock_code']}: {e}")
    alive = [c for c in alive if info.get(c["corp_code"], {}).get("corp_cls") in MARKETS]
    print(f"[company] KOSPI/KOSDAQ {len(alive)}개", flush=True)

    # 3) 재무제표 (연도×보고서별 다중회사 조회)
    cc_list = [c["corp_code"] for c in alive]
    periods = [(y, rc, q) for y in range(today.year - config.YEARS_BACK, today.year + 1)
               for rc, q in REPORTS]
    # 아직 마감 안 된 분기는 제외 (분기말 + 30일 이전엔 공시가 없음)
    periods = [p for p in periods
               if dt.date(p[0], p[2] * 3, 28) + dt.timedelta(days=30) <= today]
    recent = set(periods[-4:])
    reports = {}
    for y, rc, q in periods:
        store = dart.multi_accounts(cc_list, y, rc, refresh=args.refresh_recent and (y, rc, q) in recent)
        by_stock = {}
        for row in store.get("_by_stock", []):
            by_stock.setdefault(row.get("stock_code"), []).append(row)
        for c in alive:
            rows = store.get(c["corp_code"]) or by_stock.get(c["stock_code"]) or []
            rep = extract_report(rows)
            if rep:
                reports.setdefault(c["stock_code"], {})[f"{y}Q{q}"] = rep
        print(f"  accounts {y} Q{q}", flush=True)

    # 4) 주식수 (가장 최근 보고서 기준) + 저장
    saved = 0
    for c in alive:
        reps = reports.get(c["stock_code"])
        if not reps:
            continue
        shares = None
        for key in sorted(reps, reverse=True)[:3]:
            y, q = int(key[:4]), int(key[-1])
            rc = dict((qq, r) for r, qq in REPORTS)[q]
            try:
                shares = parse_shares(dart.shares(c["corp_code"], y, rc))
            except Exception:  # noqa: BLE001
                shares = None
            if shares:
                break
        ci = info[c["corp_code"]]
        rec = {
            "code": c["stock_code"], "corp_code": c["corp_code"],
            "name": ci.get("stock_name") or c["name"],
            "market": MARKETS[ci["corp_cls"]], "induty_code": ci.get("induty_code", ""),
            "shares": shares, "reports": reps, "prices": prices[c["stock_code"]],
            "updated": today.isoformat(),
        }
        with open(os.path.join(out_dir, f"{c['stock_code']}.json"), "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False)
        saved += 1
    print(f"[done] {saved}개 종목 저장", flush=True)


if __name__ == "__main__":
    main()
