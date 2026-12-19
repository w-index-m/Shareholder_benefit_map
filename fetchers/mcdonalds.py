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
# 特殊な立地の店は「要確認」にする(アプリで注意書きが出る)。
SPECIAL = ["空港", "サービスエリア", "パーキングエリア", "ＳＡ", "ＰＡ", "SA", "PA", "球場",
           "スタジアム", "ドーム", "競馬場", "競輪場", "大学", "病院", "基地", "駐屯地", "遊園地",
           "動物園", "サーキット"]
NOTE_SPECIAL = "特殊な立地のため要確認(公式は一部店舗で優待券が使えないとしている)"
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


def parse_store(page: str, code: str) -> dict | None:
    lines = text_lines(page)
    name = ""
    m = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", page)
    if m:
        name = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))).strip()
    if not name or "マクドナルド" == name:
        t = re.search(r"(?is)<title>(.*?)</title>", page)
        name = html.unescape(t.group(1)).split("|")[0].split("｜")[0].strip() if t else ""
    name = re.sub(r"[（(][^）)]*[ァ-ヶー]+[^）)]*[）)]\s*$", "", name).strip()  # 読み仮名を外す
    name = re.sub(r"^マクドナルド\s*", "", name).strip()

    addr = ""
    for ln in lines:
        s = unicodedata.normalize("NFKC", ln)
        m = re.search(r"〒?\s*\d{3}-?\d{4}\s*(.+)", s)
        cand = m.group(1) if m else s
        cand = re.sub(r"^(住所|所在地)\s*[:：]?\s*", "", cand)
        if any(cand.startswith(p) for p in PREFS) and re.search(r"\d", cand):
            addr = cand.strip()
            break
    tel = ""
    for ln in lines:
        m = re.search(r"(0\d{1,4}-\d{1,4}-\d{3,4})", unicodedata.normalize("NFKC", ln))
        if m:
            tel = m.group(1)
            break
    if not (name and addr):
        return None
    pref = next((p for p in PREFS if addr.startswith(p)), PREF_CODE.get(code[:2], ""))
    lat, lon = find_coords(page)
    text = "\n".join(lines)
    ok, note = "可", ""
    if re.search(r"株主(ご)?優待[^。\n]{0,40}(ご利用いただけません|ご利用頂けません|利用不可|対象外)", text):
        ok, note = "不可", NOTE_PAGE_NG
    elif any(k in name for k in SPECIAL):
        ok, note = "要確認", NOTE_SPECIAL
    return {
        "会社": COMPANY,
        "店舗名": name,
        "住所": addr[len(pref):] if addr.startswith(pref) else addr,
        "電話番号": tel,
        "都道府県": pref,
        "ブランド": COMPANY,
        "緯度": lat,
        "経度": lon,
        "利用可否": ok,
        "備考": note,
        "_url": STORE_URL.format(code=code),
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
            for kw in ("lat", "lng", "latitude", "maps", "geo"):
                for m in list(re.finditer(kw, page))[:3]:
                    print(f"  [{kw}] …{page[max(0, m.start() - 80): m.end() + 80]!r}")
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
        f"・この一覧では、特殊な立地({'・'.join(SPECIAL[:6])} など)の店を「要確認」にしている",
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
