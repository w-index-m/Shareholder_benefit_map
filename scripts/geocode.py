"""
scripts/geocode.py
住所 → 緯度経度。作り直しスクリプトから使う(アプリの表示中には使わない)。

1. 国土地理院の住所検索 (msearch.gsi.go.jp) … 日本の住所に強い。キー不要。
2. 見つからなければ Nominatim (OpenStreetMap) … 住所を短くしながら再試行。

どちらも 1 秒に 1 件まで(Nominatim の利用規約)。結果は data/geocode_cache.csv に残し、
次回からは問い合わせない。
"""
from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from geocoder import _address_variants  # noqa: E402  住所の短縮の決まりは既存のものを使う
from store_data import GEOCODE_CACHE_CSV, read_csv, write_csv  # noqa: E402

GSI_URL = "https://msearch.gsi.go.jp/address-search/AddressSearch"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
# 個人の情報は入れない(アプリ名と用途だけ)
USER_AGENT = "ShareholderBenefitMap/7.0 (store list geocoding; batch, 1 req/s)"
INTERVAL = 1.1
CACHE_COLUMNS = ["住所キー", "緯度", "経度", "取得元"]

_last = 0.0


def _wait():
    global _last
    d = time.monotonic() - _last
    if d < INTERVAL:
        time.sleep(INTERVAL - d)
    _last = time.monotonic()


def _get_json(url: str):
    _wait()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # 一時的な失敗は少し待って再試行
            print(f"  [geocode] {e} ({attempt + 1}/3)", file=sys.stderr)
            time.sleep(3 * (attempt + 1))
    return None


def _in_japan(lat: float, lon: float) -> bool:
    return 20.0 <= lat <= 46.0 and 122.0 <= lon <= 154.0


def key_of(pref: str, address: str) -> str:
    addr = unicodedata.normalize("NFKC", address).strip()
    return addr if addr.startswith(pref) else f"{pref}{addr}"


def clean_address(full: str) -> str:
    """建物名・階数を外した住所(番地まで)。"""
    s = unicodedata.normalize("NFKC", full)
    s = re.sub(r"[−‐―－](?=\d)", "-", s)  # 長音や別のハイフンで書かれた番地をそろえる
    return _address_variants(s)[0]


def _city(addr: str) -> str:
    """住所の先頭の市区町村(郡)。例: 仙台市青葉区中央1-1-1 → 仙台市"""
    m = re.match(r"^(.+?(?:市|区|郡|町|村))", addr)
    return m.group(1) if m else ""


def gsi(query: str, pref: str):
    """国土地理院の住所検索。答えの住所が同じ都道府県・同じ市区町村のときだけ使う。"""
    rest = query[len(pref):] if pref and query.startswith(pref) else query
    city = _city(rest)
    data = _get_json(f"{GSI_URL}?{urllib.parse.urlencode({'q': query})}")
    for item in data or []:
        title = item.get("properties", {}).get("title", "")
        lon, lat = item.get("geometry", {}).get("coordinates", [None, None])
        if lat is None or not _in_japan(lat, lon):
            continue
        if pref and not title.startswith(pref):
            continue
        if city and city not in title:
            continue
        return round(lat, 6), round(lon, 6)
    # PDF の書き間違い(「千葉県千葉長生郡…」のように県名が重なる)をもう一度だけ試す
    short = pref.rstrip("都道府県") if pref != "北海道" else ""
    if short and rest.startswith(short) and len(rest) > len(short) + 2:
        return gsi(pref + rest[len(short):], pref)
    return None


def nominatim(full: str):
    for v in _address_variants(full):
        q = urllib.parse.urlencode({"q": v, "format": "json", "limit": 1,
                                    "countrycodes": "jp", "accept-language": "ja"})
        data = _get_json(f"{NOMINATIM_URL}?{q}")
        if data:
            lat, lon = float(data[0]["lat"]), float(data[0]["lon"])
            if _in_japan(lat, lon):
                return round(lat, 6), round(lon, 6), v
    return None


class Geocoder:
    def __init__(self, path: Path = GEOCODE_CACHE_CSV, retry_missing: bool = False):
        self.path = path
        self.retry_missing = retry_missing
        self.cache = {r["住所キー"]: r for r in read_csv(path)}
        self.asked = 0

    def save(self):
        rows = sorted(self.cache.values(), key=lambda r: r["住所キー"])
        write_csv(self.path, rows, CACHE_COLUMNS)

    def lookup(self, pref: str, address: str) -> tuple[str, str]:
        key = key_of(pref, address)
        hit = self.cache.get(key)
        if hit and (hit["緯度"] or not self.retry_missing):
            return hit["緯度"], hit["経度"]
        self.asked += 1
        full = key
        r = gsi(clean_address(full), pref)
        src = "国土地理院"
        if not r:
            n = nominatim(full)
            r, src = ((n[0], n[1]), "Nominatim") if n else (None, "見つからず")
        lat, lon = (str(r[0]), str(r[1])) if r else ("", "")
        self.cache[key] = {"住所キー": key, "緯度": lat, "経度": lon, "取得元": src}
        if self.asked % 25 == 0:
            self.save()  # 途中で止まっても続きから
        return lat, lon
