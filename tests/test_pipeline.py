"""DART 응답 형식(공식 문서 기준)을 흉내 낸 고정 데이터로 계산 로직을 검증합니다."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pipeline import analyze as an  # noqa: E402
from pipeline.fetch import extract_report  # noqa: E402
from pipeline.sources.dart import parse_corp_codes, parse_shares  # noqa: E402
from pipeline.sources.naver_price import parse  # noqa: E402


def row(acc, fs, amt, add=None, rcept="20240514000123"):
    return {"account_nm": acc, "fs_div": fs, "thstrm_amount": amt, "thstrm_add_amount": add, "rcept_no": rcept}


def test_extract_prefers_consolidated_and_cumulative():
    rows = [
        row("매출액", "CFS", "300", "900"), row("영업이익", "CFS", "30", "90"),
        row("당기순이익(손실)", "CFS", "20", "60"), row("자본총계", "CFS", "1,000"),
        row("부채총계", "CFS", "500"), row("자산총계", "CFS", "1,500"),
        row("매출액", "OFS", "999", "999"),
    ]
    r = extract_report(rows)
    assert r["consolidated"] is True
    assert r["revenue_cum"] == 900 and r["op_cum"] == 90 and r["ni_cum"] == 60
    assert r["equity"] == 1000 and r["filed"] == "2024-05-14"


def test_extract_falls_back_to_separate_and_financial_names():
    r = extract_report([row("영업수익", "OFS", "50"), row("영업이익", "OFS", "-5")])
    assert r["consolidated"] is False and r["revenue_cum"] == 50 and r["op_cum"] == -5


def make_reports(years, q_rev=100.0, growth=0.1):
    reps, v = {}, q_rev
    for y in years:
        cum = 0
        for q in range(1, 5):
            cum += v
            reps[f"{y}Q{q}"] = {"revenue_cum": cum, "op_cum": cum * .1, "ni_cum": cum * .08,
                                "equity": 1000 + y, "liabilities": 500, "assets": 1500,
                                "filed": f"{y + (q == 4)}-{(q * 3 + 2) % 12 or 12:02d}-15"}
            v *= 1 + growth / 4
    return reps


def test_quarters_from_cumulative_and_ttm():
    qs = an.build_quarters(make_reports([2022, 2023]))
    by = {q["key"]: q for q in qs}
    assert abs(by["2022Q2"]["revenue"] - 102.5) < 1e-9
    assert by["2022Q3"]["revenue_ttm"] is None
    assert abs(by["2023Q4"]["revenue_ttm"] - sum(by[f"2023Q{i}"]["revenue"] for i in range(1, 5))) < 1e-9


def test_missing_quarter_breaks_ttm():
    reps = make_reports([2022, 2023])
    del reps["2023Q2"]
    by = {q["key"]: q for q in an.build_quarters(reps)}
    assert by["2023Q3"]["revenue"] is None
    assert by["2023Q4"]["revenue_ttm"] is None


def test_spearman_and_percentile():
    assert abs(an.spearman([1, 2, 3, 4], [10, 20, 30, 40]) - 1) < 1e-9
    assert abs(an.spearman([1, 2, 3, 4], [4, 3, 2, 1]) + 1) < 1e-9
    assert an.percentile_rank([1, 2, 3, 4], 3) == .5


def test_parsers():
    xml = b"<result><list><corp_code>00126380</corp_code><corp_name>A</corp_name><stock_code>005930</stock_code></list><list><corp_code>1</corp_code><corp_name>B</corp_name><stock_code> </stock_code></list></result>"
    assert parse_corp_codes(xml) == [{"corp_code": "00126380", "name": "A", "stock_code": "005930"}]
    assert parse_shares({"list": [{"se": "보통주", "istc_totqy": "1,000", "tesstk_co": "100"}]}) == 900
    name, rows = parse('<chartdata symbol="1" name="X"><item data="20261204|1|2|0|1.5|10" /></chartdata>')
    assert name == "X" and rows == [["2026-12-04", 1.5, 10]]
