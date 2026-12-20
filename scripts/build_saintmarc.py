"""
scripts/build_saintmarc.py
サンマルクホールディングスの株主優待カードが使える国内店舗の一覧を、公式の店舗検索
(https://www.saint-marc-hd.com/hd/search_index/) から作り直す。

- 店舗検索の画面が使っている API (POST /api/shop/search/hd/) を 100 件ずつ読む。
  robots.txt は無い(404)。2 秒に 1 回まで。
- 公式の店舗検索に載っているのは自社サイトの 22 ブランド。京都勝牛・NICK STOCK・
  牛かつもと村などは別サイトなので、ここでは extras(scripts/saintmarc_extras.csv)から足す。
- 割引率と対象外の店舗は公式の株主優待ページ
  (https://www.saint-marc-hd.com/hd/ir/investor/、2026-10-01 時点の記載、2026-12-20 に確認)
  を写したもの。記載が変わったら BRANDS / EXCLUDED を直す。
- 店名が「【閉店】」で始まる店は入れない。海外店舗は優待の対象外(検索にも出ない)。

出力: data/stores/サンマルク.csv(列は store_data.STORE_COLUMNS と同じ)
使い方: python scripts/build_saintmarc.py [--limit N]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import sys
import time
import unicodedata
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "stores" / "サンマルク.csv"
NOTES = ROOT / "data" / "notes" / "サンマルク.txt"
EXTRAS = ROOT / "scripts" / "saintmarc_extras.csv"

BASE = "https://www.saint-marc-hd.com"
API = BASE + "/api/shop/search/hd/"
SOURCE_PAGE = BASE + "/hd/ir/investor/"
USER_AGENT = "ShareholderBenefitMap/7.0 (+https://github.com/w-index-m/shareholder_benefit_map)"
INTERVAL = 2.0
PAGE = 100
COMPANY = "サンマルク"

COLUMNS = ["会社", "店舗名", "住所", "電話番号", "都道府県", "ブランド",
           "緯度", "経度", "利用可否", "備考"]

PREFS = [
    "北海道", "青森県", "岩手県", "宮城県", "秋田県", "山形県", "福島県",
    "茨城県", "栃木県", "群馬県", "埼玉県", "千葉県", "東京都", "神奈川県",
    "新潟県", "富山県", "石川県", "福井県", "山梨県", "長野県", "岐阜県",
    "静岡県", "愛知県", "三重県", "滋賀県", "京都府", "大阪府", "兵庫県",
    "奈良県", "和歌山県", "鳥取県", "島根県", "岡山県", "広島県", "山口県",
    "徳島県", "香川県", "愛媛県", "高知県", "福岡県", "佐賀県", "長崎県",
    "熊本県", "大分県", "宮崎県", "鹿児島県", "沖縄県",
]

# 店舗検索のブランド番号(ロゴ画像の URL /upload/brand/<番号>/ に出る) → (ブランド名, 割引率)
# 名前と割引率は公式の株主優待ページの書き方に合わせる。
BRANDS = {
    3: ("ベーカリーレストラン・サンマルク", 20),
    22: ("サンマルクカフェ", 20),
    21: ("ベーカリーレストラン・バケット", 20),
    27: ("BISTRO309", 20),
    28: ("ブレッドガーデン", 20),
    29: ("パントリエ", 20),
    73: ("BAKERY RESTAURANT C", 20),
    82: ("BAKERY CAFE C", 20),
    20: ("生麺専門鎌倉パスタ", 20),
    32: ("ぎをん椿庵", 20),
    66: ("てっぱんのスパゲッティ", 20),
    70: ("おだしもん", 20),
    4: ("神戸元町ドリア", 20),
    5: ("グリル蔵敷", 20),
    44: ("チーズ&ドリア.スイーツ", 20),
    6: ("台湾小籠包", 20),
    46: ("石焼炒飯店", 20),
    42: ("九份小籠包", 20),
    1: ("倉式珈琲店", 20),
    74: ("グリル&ベーカリー ザ・シーズン", 20),
    26: ("天ぷら天清", 20),
    23: ("すし処函館市場", 10),
}

# 公式の株主優待ページにある対象外の店舗: (ブランド, 店舗名に含まれる語)
EXCLUDED = [
    ("てっぱんのスパゲッティ", "BOOKHOME"),
    ("牛カツ京都勝牛", "東京ドーム"),
    ("牛カツ京都勝牛", "みずほPayPayドーム"),
    ("NICK STOCK", "東京ドーム"),
    ("喫茶マドラグ", "大丸神戸社員食堂"),
    ("喫茶マドラグ", "大丸梅田社員食堂"),
]

_last = 0.0


def post(body: dict) -> dict:
    global _last
    d = time.monotonic() - _last
    if d < INTERVAL:
        time.sleep(INTERVAL - d)
    _last = time.monotonic()
    req = urllib.request.Request(
        API, data=json.dumps(body).encode(), method="POST",
        headers={"User-Agent": USER_AGENT, "Content-Type": "application/json",
                 "Accept": "application/json", "Referer": BASE + "/hd/search/"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)["result"]
        except Exception as e:
            print(f"  offset {body.get('offset')}: {e} ({attempt + 1}/3)", file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    raise SystemExit("公式の店舗検索から読めませんでした")


def nfkc(s: str) -> str:
    return unicodedata.normalize("NFKC", s or "").strip()


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("\u3000", " ")).strip()


def pref_of(addr: str) -> str:
    a = clean(addr)
    return next((p for p in PREFS if a.startswith(p)), "")


def excluded(brand: str, name: str) -> bool:
    n = nfkc(name).replace(" ", "").lower()
    return any(b == brand and nfkc(w).replace(" ", "").lower() in n for b, w in EXCLUDED)


def fetch_all(limit: int = 0) -> list[dict]:
    first = post({"type": "list", "offset": 0, "limit": PAGE})
    total, items = first["total"], list(first["data"])
    print(f"公式の店舗検索: {total} 件")
    off = PAGE
    while off < total and (not limit or len(items) < limit):
        items += post({"type": "list", "offset": off, "limit": PAGE})["data"]
        off += PAGE
    return items[:limit] if limit else items


def to_row(s: dict) -> dict | None:
    name = clean(s.get("name"))
    if name.startswith("【閉店】"):
        return None
    m = re.search(r"/upload/brand/(\d+)/", s.get("brandLogo") or "")
    bid = int(m.group(1)) if m else None
    if bid not in BRANDS:
        print(f"  ブランド不明のため除外: {name} ({bid})", file=sys.stderr)
        return None
    brand, rate = BRANDS[bid]
    pos = s.get("position") or {}
    usable = "不可" if excluded(brand, name) else "可"
    note = f"{rate}%割引"
    if usable == "不可":
        note = "公式の株主優待ページで対象外の店舗"
    url = BASE + s["url"] if s.get("url") else ""
    return {
        "会社": COMPANY, "店舗名": name, "住所": clean(s.get("address")),
        "電話番号": clean(s.get("phone")), "都道府県": pref_of(s.get("address")),
        "ブランド": brand,
        "緯度": f"{pos['lat']:.6f}" if pos.get("lat") else "",
        "経度": f"{pos['lng']:.6f}" if pos.get("lng") else "",
        "利用可否": usable, "備考": f"{note} {url}".strip(),
    }


def extras() -> list[dict]:
    """別サイトのブランド(京都勝牛・もと村など)。手で確かめた行を読む。"""
    if not EXTRAS.exists():
        return []
    with EXTRAS.open(encoding="utf-8-sig") as f:
        rows = [dict(r) for r in csv.DictReader(f)]
    for r in rows:
        r["会社"] = COMPANY
        if excluded(r["ブランド"], r["店舗名"]):
            r["利用可否"] = "不可"
            r["備考"] = ("公式の株主優待ページで対象外の店舗 " + r.get("備考", "")).strip()
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    rows = [r for r in map(to_row, fetch_all(a.limit)) if r]
    ex = extras()
    missing = [r for r in ex if not r.get("緯度")]
    if missing:
        # 別サイトの店は座標が無いので、既存の作り直しと同じ geocode.py で付ける
        sys.path.insert(0, str(ROOT / "scripts"))
        from geocode import Geocoder
        g = Geocoder()
        for r in missing:
            r["緯度"], r["経度"] = g.lookup(r["都道府県"], r["住所"])
        g.save()
        print(f"緯度経度: {sum(1 for r in missing if r['緯度'])}/{len(missing)} 件")
    rows += ex
    rows.sort(key=lambda r: (PREFS.index(r["都道府県"]) if r["都道府県"] in PREFS else 99,
                             r["ブランド"], r["店舗名"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    today = dt.date.today().isoformat()
    NOTES.parent.mkdir(parents=True, exist_ok=True)
    NOTES.write_text(
        f"サンマルクホールディングス 株主優待カード(出典: {SOURCE_PAGE}、{today} 作成)\n"
        "- 割引: 多くのブランドが 20%、すし処函館市場(宝田水産を含む)と京都勝牛・NICK STOCK・"
        "Gottie's BEEF・Hamburg Conel・牛かつもと村/壱弐参/浅草 牛かつ/いろは・喫茶マドラグ・"
        "喫茶ガボールは 10%(各店の「備考」に書いてあります)\n"
        "- 対象外: 海外店舗、てっぱんのスパゲッティ BOOKHOME店、京都勝牛 東京ドーム店・"
        "みずほPayPayドーム店、NICK STOCK 東京ドーム店、喫茶マドラグ 大丸神戸社員食堂店・"
        "大丸梅田社員食堂店\n"
        "- 同伴者も一括払いなら同じ割引。他のカード・割引券との併用不可\n"
        "- 2027年3月31日基準日から半年以上の継続保有が必要\n",
        encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {len(rows)} 件")
    _update_companies(len(rows), today)


def _update_companies(n: int, today: str) -> None:
    p = ROOT / "data" / "companies.csv"
    with p.open(encoding="utf-8-sig") as f:
        rd = csv.DictReader(f)
        cols, rows = rd.fieldnames, list(rd)
    row = {"会社": COMPANY, "正式名称": "サンマルクホールディングス",
           "店舗一覧URL": BASE + "/hd/search_index/", "基準日": today,
           "店舗数": str(n), "更新日": today, "公開": "可"}
    for r in rows:
        if r["会社"] == COMPANY:
            r.update(row)
            break
    else:
        rows.append(row)
    with p.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
