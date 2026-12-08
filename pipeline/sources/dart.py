"""OpenDART (금융감독원 전자공시) API 클라이언트.

https://opendart.fss.or.kr 에서 무료 인증키를 발급받아 DART_API_KEY 로 넣습니다.
하루 20,000건 호출 제한이 있으므로 응답은 data/raw 아래에 캐시합니다.
"""
import io
import json
import os
import time
import zipfile
import xml.etree.ElementTree as ET

import requests

BASE = "https://opendart.fss.or.kr/api"
# 보고서 코드: 1분기, 반기, 3분기, 사업보고서 (분기 순서대로)
REPORTS = [("11013", 1), ("11012", 2), ("11014", 3), ("11011", 4)]


class DartError(RuntimeError):
    pass


class Dart:
    def __init__(self, api_key, cache_dir, session=None, pause=0.08):
        if not api_key:
            raise DartError("DART_API_KEY 가 없습니다. README 의 'OpenDART 인증키' 단계를 보세요.")
        self.key = api_key
        self.cache = cache_dir
        self.s = session or requests.Session()
        self.pause = pause
        os.makedirs(cache_dir, exist_ok=True)

    # ── 공통 ──
    def _get(self, path, **params):
        params["crtfc_key"] = self.key
        for attempt in range(4):
            try:
                r = self.s.get(f"{BASE}/{path}", params=params, timeout=30)
                r.raise_for_status()
                time.sleep(self.pause)
                return r
            except requests.RequestException:
                if attempt == 3:
                    raise
                time.sleep(2 ** attempt)

    def _json(self, path, **params):
        data = self._get(path, **params).json()
        status = data.get("status")
        if status == "013":  # 조회된 데이터 없음
            return {"status": "013", "list": []}
        if status != "000":
            raise DartError(f"{path}: {status} {data.get('message')}")
        return data

    def _cached(self, name, fn, refresh=False):
        path = os.path.join(self.cache, name)
        if not refresh and os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        data = fn()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        return data

    # ── 고유번호 (상장사 목록) ──
    def corp_codes(self, refresh=False):
        def fetch():
            r = self._get("corpCode.xml")
            with zipfile.ZipFile(io.BytesIO(r.content)) as z:
                xml = z.read(z.namelist()[0])
            return parse_corp_codes(xml)
        return self._cached("corpcodes.json", fetch, refresh)

    # ── 기업개황 (업종, 시장구분) ──
    def company(self, corp_code):
        return self._cached(f"company/{corp_code}.json",
                            lambda: self._json("company.json", corp_code=corp_code))

    # ── 다중회사 주요계정 (최대 100개씩) ──
    def multi_accounts(self, corp_codes, year, reprt_code, refresh=False):
        """corp_codes 묶음의 한 보고서 주요계정. 결과는 (연도,보고서)별 파일 하나에 누적 캐시."""
        name = f"accounts/{year}_{reprt_code}.json"
        path = os.path.join(self.cache, name)
        store = {}
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                store = json.load(f)
        todo = [c for c in corp_codes if refresh or c not in store]
        for i in range(0, len(todo), 100):
            chunk = todo[i:i + 100]
            data = self._json("fnlttMultiAcnt.json", corp_code=",".join(chunk),
                              bsns_year=str(year), reprt_code=reprt_code)
            got = {c: [] for c in chunk}
            for row in data.get("list", []):
                cc = row.get("corp_code")
                if cc in got:
                    got[cc].append(row)
                else:  # 응답에 corp_code 가 없는 경우 stock_code 로 매칭
                    got.setdefault("_by_stock", []).append(row)
            by_stock = got.pop("_by_stock", [])
            store.update(got)
            if by_stock:
                store.setdefault("_by_stock", []).extend(by_stock)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(store, f, ensure_ascii=False)
        return store

    # ── 주식 총수 ──
    def shares(self, corp_code, year, reprt_code):
        return self._cached(f"shares/{corp_code}_{year}_{reprt_code}.json",
                            lambda: self._json("stockTotqySttus.json", corp_code=corp_code,
                                               bsns_year=str(year), reprt_code=reprt_code))


def parse_corp_codes(xml_bytes):
    """CORPCODE.xml → 상장사만 [{corp_code, name, stock_code}]"""
    root = ET.fromstring(xml_bytes)
    out = []
    for el in root.iter("list"):
        stock = (el.findtext("stock_code") or "").strip()
        if not stock:
            continue
        out.append({"corp_code": el.findtext("corp_code").strip(),
                    "name": (el.findtext("corp_name") or "").strip(),
                    "stock_code": stock})
    return out


def to_num(v):
    if v is None:
        return None
    v = str(v).replace(",", "").strip()
    if v in ("", "-"):
        return None
    try:
        return float(v)
    except ValueError:
        return None


def parse_shares(resp):
    """stockTotqySttus 응답 → 보통주 유통주식수(발행주식 - 자기주식)."""
    rows = resp.get("list", [])
    common = next((r for r in rows if r.get("se", "").replace(" ", "") == "보통주"), None)
    row = common or next((r for r in rows if "합계" in r.get("se", "")), None)
    if not row:
        return None
    issued = to_num(row.get("istc_totqy"))
    treasury = to_num(row.get("tesstk_co")) or 0
    if not issued:
        return None
    return issued - treasury
