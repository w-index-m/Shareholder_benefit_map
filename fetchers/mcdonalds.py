"""
fetchers/mcdonalds.py
日本マクドナルド公式の店舗検索(map.mcdonalds.co.jp)から、指定した都道府県の店舗を集めて
data/stores/マクドナルド.csv を作り直す。PDF ではなく Web から取るので scripts/build_stores.py とは別。

- 店舗ページの一覧は公式のサイトマップ(robots.txt に載っているもの)から取る。
  店舗コードの先頭 2 桁は都道府県コード(13 = 東京都、14 = 神奈川県)。
- アクセスは 1 件ずつ、既定で 1.5 秒あける。
- 緯度経度は店舗ページにあればそれ、無ければ scripts/geocode.py(国土地理院 → Nominatim)。

使い方:
    python fetchers/mcdonalds.py                      # 東京都・神奈川県
    python fetchers/mcdonalds.py --prefs 13 14 12     # 千葉県も
    python fetchers/mcdonalds.py --limit 3 --dump     # 試しに 3 件、ページの中身を表示
    python fetchers/mcdonalds.py --no-geocode
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import sys
import time
import unicodedata
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from store_data import (COMPANY_COLUMNS, COMPANIES_CSV, DATA_DIR, PREFS,  # noqa: E402
                        STORE_COLUMNS, STORES_DIR, read_csv, write_csv)

COMPANY = "マクドナルド"
OFFICIAL_NAME = "日本マクドナルドホールディングス"
SITEMAP = "https://map.mcdonalds.co.jp/sitemap.xml"
STORE_URL = "https://map.mcdonalds.co.jp/map/{code}"
BENEFIT_URL = "https://www.mcd-holdings.co.jp/ir/individual/shareholder_benefits/"
USER_AGENT = "ShareholderBenefitMap/7.0 (store list; 1 req per 1.5s)"
JST = dt.timezone(dt.timedelta(hours=9))
PREF_CODE = {f"{i + 1:02d}": p for i, p in enumerate(PREFS)}

# 公式は「一部ご利用いただけない店舗がございます」とするが一覧は出していない。
# 店舗ページの「特殊立地店舗」アイコン(condition-18)が付いた店は「要確認」にする(アプリで注意書きが出る)。
SPECIAL_ICON = "18"
NOTE_SPECIAL = "特殊立地店舗(公式は一部店舗で優待券が使えないとしている。行く前に店舗へ確認)"
NOTE_PAGE_NG = "店舗ページに優待券が使えない旨の記載あり"

_last = 0.0


def fetch(url: str, interval: float) -> str:
    global _last
    d = time.monotonic() - _last
    if d < interval:
        time.sleep(interval - d)
    _last = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            print(f"  [fetch] {url}: {e} ({attempt + 1}/3)", file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    return ""


def store_codes(prefs: list[str], interval: float) -> list[str]:
    xml = fetch(SITEMAP, interval)
    codes = sorted(set(re.findall(r"/map/(\d{5,})<", xml)))
    return [c for c in codes if c[:2] in prefs]


def text_lines(page: str) -> list[str]:
    body = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", page)
    body = re.sub(r"(?i)<br\s*/?>|</(p|div|li|dd|dt|tr|h\d|span|td|th|a)>", "\n", body)
    body = html.unescape(re.sub(r"<[^>]+>", " ", body))
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in body.split("\n")]
    return [ln for ln in lines if ln]


def find_coords(page: str):
    pats = [
        r'"latitude"\s*:\s*"?(-?\d+\.\d+)"?\s*,\s*"longitude"\s*:\s*"?(-?\d+\.\d+)',
        r'"lat"\s*:\s*"?(-?\d+\.\d+)"?\s*,\s*"(?:lng|lon)"\s*:\s*"?(-?\d+\.\d+)',
        r'data-lat="(-?\d+\.\d+)"[^>]*data-(?:lng|lon)="(-?\d+\.\d+)"',
        r"[?&](?:q|ll|center|daddr|destination)=(-?\d+\.\d+)(?:,|%2C)(-?\d+\.\d+)",
        r"@(-?\d+\.\d+),(-?\d+\.\d+)",
        r'name="(?:geo\.position|ICBM)"\s+content="(-?\d+\.\d+)[;,]\s*(-?\d+\.\d+)',
    ]
    for p in pats:
        m = re.search(p, page)
        if m:
            lat, lon = float(m.group(1)), float(m.group(2))
            if 20 <= lat <= 46 and 122 <= lon <= 154:
                return f"{lat:.6f}", f"{lon:.6f}"
    return "", ""


def _txt(fragment: str) -> str:
    t = html.unescape(re.sub(r"<[^>]+>", " ", fragment))
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", t)).strip()


def parse_store(page: str, code: str) -> dict | None:
    """店舗ページ(サーバー側で描画された HTML)から 1 店分を読む。"""
    m = re.search(r'class="shopName">(.*?)</span>', page, re.S)
    name = _txt(m.group(1)) if m else ""
    m = re.search(r'<li class="address">.*?<span class="text">(.*?)</span>', page, re.S)
    addr = _txt(re.sub(r"(?s)<a\b.*?</a>", "", m.group(1))) if m else ""
    m = re.search(r'<li class="phone">.*?<span class="text">(.*?)</span>', page, re.S)
    tel = _txt(m.group(1)) if m else ""
    m = re.search(r'<ul class="icon">(.*?)</ul>', page, re.S)
    icons = set(re.findall(r'condition-(\d+)', m.group(1))) if m else set()
    if not (name and addr):
        return None
    pref = next((p for p in PREFS if addr.startswith(p)), PREF_CODE.get(code[:2], ""))
    lat, lon = find_coords(page)
    ok, note = "可", ""
    if re.search(r"株主(ご)?優待[^。<]{0,40}(ご利用いただけません|ご利用頂けません|利用不可|対象外)", page):
        ok, note = "不可", NOTE_PAGE_NG
    elif SPECIAL_ICON in icons:
        ok, note = "要確認", NOTE_SPECIAL
    return {
        "会社": COMPANY,
        "店舗名": f"{COMPANY} {name}",
        "住所": addr[len(pref):].strip() if addr.startswith(pref) else addr,
        "電話番号": tel,
        "都道府県": pref,
        "ブランド": COMPANY,
        "緯度": lat,
        "経度": lon,
        "利用可否": ok,
        "備考": note,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefs", nargs="+", default=["13", "14"], help="都道府県コード(既定: 13 14)")
    ap.add_argument("--interval", type=float, default=1.5, help="アクセスの間隔(秒)")
    ap.add_argument("--limit", type=int, default=0, help="試しに先頭 N 件だけ(CSV は書かない)")
    ap.add_argument("--dump", action="store_true", help="ページの中身(テキスト)を表示する")
    ap.add_argument("--no-geocode", action="store_true")
    a = ap.parse_args()

    codes = store_codes(a.prefs, a.interval)
    print(f"サイトマップの店舗: {len(codes)} 件({', '.join(a.prefs)})")
    if not codes:
        print("店舗が見つかりません。サイトマップの形が変わった可能性があります。")
        sys.exit(1)
    if a.limit:
        codes = codes[: a.limit]

    stores, failed = [], []
    for i, code in enumerate(codes, 1):
        page = fetch(STORE_URL.format(code=code), a.interval)
        if a.dump:
            print(f"----- {code} ({len(page)} bytes)")
            print("\n".join(text_lines(page)[:80]))
            m = re.search(r'<div id="detail-content">(.*?)<div style="display: none;">', page, re.S)
            print("  [html]", re.sub(r"\s+", " ", m.group(1))[:4000] if m else page[:2000])
        s = parse_store(page, code) if page else None
        if s and s["都道府県"] in [PREF_CODE.get(p) for p in a.prefs]:
            stores.append(s)
        else:
            failed.append(code)
        if i % 50 == 0:
            print(f"  {i}/{len(codes)}")
    print(f"読み取れた店舗: {len(stores)} 件 / 読み取れず: {len(failed)} 件 {failed[:20]}")
    if a.limit:
        for s in stores:
            print(s)
        return
    if len(stores) < len(codes) * 0.8:
        print("読み取れた店舗が少なすぎます。ページの形が変わった可能性があるので CSV は変えません。")
        sys.exit(1)

    if not a.no_geocode:
        from geocode import Geocoder
        g = Geocoder()
        for s in stores:
            if not s["緯度"]:
                s["緯度"], s["経度"] = g.lookup(s["都道府県"], s["住所"])
        g.save()
    got = sum(bool(s["緯度"]) for s in stores)
    print(f"緯度経度あり: {got}/{len(stores)} 件")

    stores.sort(key=lambda s: (s["都道府県"], s["住所"]))
    write_csv(STORES_DIR / f"{COMPANY}.csv", stores, STORE_COLUMNS)
    today = dt.datetime.now(JST).strftime("%Y-%m-%d")
    by_pref = {}
    for s in stores:
        by_pref[s["都道府県"]] = by_pref.get(s["都道府県"], 0) + 1
    notes = DATA_DIR / "notes" / f"{COMPANY}.txt"
    notes.parent.mkdir(parents=True, exist_ok=True)
    notes.write_text("\n".join([
        f"出典: 日本マクドナルド 店舗検索 https://map.mcdonalds.co.jp/ (サイトマップ {SITEMAP})",
        f"取得日: {today}  対象: {', '.join(PREF_CODE[p] for p in a.prefs)}",
        "件数: " + ", ".join(f"{k} {v}" for k, v in by_pref.items()),
        f"読み取れなかった店舗コード: {', '.join(failed) or 'なし'}",
        f"優待の決まり: {BENEFIT_URL}",
        "・日本国内のマクドナルド店舗で利用可(一部利用できない店舗あり。公式は一覧を出していない)",
        "・デリバリー、モバイルオーダー、セルフオーダーキオスクでは使えない",
        "・McCafé のスムージー・フラッペ、マックカフェバイバリスタの商品は対象外",
        "・この一覧では、店舗ページに「特殊立地店舗」のアイコンがある店を「要確認」にしている",
        f"緯度経度: 店舗ページにあればその値、無ければ国土地理院 → Nominatim(1 秒 1 件)",
    ]) + "\n", encoding="utf-8")

    companies = read_csv(COMPANIES_CSV)
    row = next((c for c in companies if c["会社"] == COMPANY), None)
    if not row:
        row = {"会社": COMPANY}
        companies.append(row)
    row.update({"正式名称": OFFICIAL_NAME, "店舗一覧URL": "https://map.mcdonalds.co.jp/",
                "基準日": today, "店舗数": str(len(stores)), "更新日": today})
    write_csv(COMPANIES_CSV, companies, COMPANY_COLUMNS)


if __name__ == "__main__":
    main()
