"""일별 주가 (수정주가 기준 일봉)."""
import re
import time

import requests

URL = "https://fchart.stock.naver.com/sise.nhn"
_ITEM = re.compile(r'<item data="([^"]+)"')
_NAME = re.compile(r'name="([^"]*)"')


def parse(xml_text):
    name_m = _NAME.search(xml_text)
    rows = []
    for raw in _ITEM.findall(xml_text):
        d, o, h, l, c, v = raw.split("|")
        if c in ("", "null"):
            continue
        rows.append([f"{d[:4]}-{d[4:6]}-{d[6:8]}", float(c), int(float(v or 0))])
    return (name_m.group(1) if name_m else None), rows


def fetch(code, count=1300, session=None, pause=0.05):
    s = session or requests
    for attempt in range(4):
        try:
            r = s.get(URL, params={"symbol": code, "timeframe": "day", "count": count,
                                   "requestType": 0}, timeout=20,
                      headers={"User-Agent": "Mozilla/5.0"})
            r.raise_for_status()
            time.sleep(pause)
            return parse(r.content.decode("euc-kr", errors="replace"))
        except requests.RequestException:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)
