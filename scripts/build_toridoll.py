"""
scripts/build_toridoll.py
トリドールホールディングスの株主優待が使える国内店舗の一覧を、公式の店舗検索
(https://stores.toridoll.com/) から作り直す。

- 店舗の URL は公式のサイトマップ (https://stores.toridoll.com/sitemap.xml) から取る。
  robots.txt で禁止されている /hidden, /global_shops は取らない。
- 各店舗ページの店舗名・住所・電話番号・座標(meta geo.position)を読む。
- 1 秒に 1 件まで。
- 対象外の店舗(券売機の店舗など)は公式の株主優待ページ
  (https://www.toridoll.com/ir/stock/shareholder) の記載を EXCLUDED に写し、
  「利用可否」を「不可」にする。記載が変わったら EXCLUDED を直す。

出力: data/stores/トリドール.csv(列は store_data.STORE_COLUMNS と同じ)
使い方: python scripts/build_toridoll.py [--limit N] [--dump DIR]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import re
import sys
import time
import unicodedata
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "stores" / "トリドール.csv"
NOTES = ROOT / "data" / "notes" / "トリドール.txt"

BASE = "https://stores.toridoll.com"
SITEMAP = BASE + "/sitemap.xml"
SOURCE_PAGE = "https://www.toridoll.com/ir/stock/shareholder"
USER_AGENT = "ShareholderBenefitMap/7.0 (store list; batch, 1 req/s)"
INTERVAL = 1.1
COMPANY = "トリドール"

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

# 店舗名・説明文に含まれる語 → ブランド名(上から順に照合)
BRANDS = [
    ("丸亀製麺", "丸亀製麺"), ("marugame", "丸亀製麺"),
    ("コナズ珈琲", "コナズ珈琲"), ("kona's", "コナズ珈琲"), ("konas", "コナズ珈琲"),
    ("肉のヤマ牛", "肉のヤマ牛"), ("ヤマ牛", "肉のヤマ牛"),
    ("とりどーる", "とりどーる"),
    ("長田本庄軒", "長田本庄軒"), ("長田 本庄軒", "長田本庄軒"),
    ("まきの", "天ぷら定食 まきの"),
    ("とん一", "とんかつとん一"), ("とんいち", "とんかつとん一"),
    ("晩杯屋", "晩杯屋"),
    ("ずんどう屋", "ラー麺ずんどう屋"), ("ずんどうや", "ラー麺ずんどう屋"),
    ("コッペ", "焼きたてコッペ製パン"),
    ("譚仔麻辣湯", "譚仔麻辣湯"), ("譚仔", "譚仔三哥米線"), ("タムジャイ", "譚仔三哥米線"), ("tamjai", "譚仔三哥米線"),
    ("いぶきうどん", "いぶきうどん"), ("ふたば製麺", "ふたば製麺"),
    ("伊吹うどん", "いぶきうどん"), ("うどん山口", "うどん山口"),
    ("palm wagon", "PALM WAGON"), ("knows coffee", "KNOWS COFFEE"),
    ("goodness", "goodNess"),
]

# 公式の株主優待ページ(2026-12-20 に確認)にある「ご利用いただけない店舗」。
# (ブランド, 店舗名に含まれる語)
EXCLUDED = [
    ("ラー麺ずんどう屋", s) for s in [
        "三宮センタープラザ", "神戸三宮", "心斎橋", "難波えびす橋", "天神橋4丁目",
        "梅田東通り", "梅田堂山", "宗右衛門町", "京都三条", "新宿歌舞伎町",
        "羽田空港第1ターミナル", "道頓堀"]
] + [
    ("いぶきうどん", s) for s in ["アトレ吉祥寺", "高円寺マシタ", "エキア北千住"]
] + [
    ("ふたば製麺", "アトレ川崎"),
] + [
    ("うどん山口", s) for s in ["伊予三島", "七尾", "安中"]
]

# 公式の対象外一覧の店舗と同じか、店舗ページの名前からは決められないもの → 「要確認」
UNCERTAIN = [
    ("いぶきうどん", "吉祥寺",
     "公式の対象外一覧の「アトレ吉祥寺店」と同じ店か店舗ページから判断できない"),
]

_KANJI_NUM = str.maketrans("一二三四五六七八九", "123456789")

_last = 0.0


def get(url: str) -> str | None:
    global _last
    d = time.monotonic() - _last
    if d < INTERVAL:
        time.sleep(INTERVAL - d)
    _last = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                               "Accept-Language": "ja"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            print(f"  {url}: {e} ({attempt + 1}/3)", file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    return None


def nfkc(s: str) -> str:
    return unicodedata.normalize("NFKC", s or "").strip()


def metas(page: str) -> dict:
    out = {}
    for m in re.finditer(r"<meta\b[^>]*>", page, re.I):
        tag = m.group(0)
        k = re.search(r'(?:name|property|itemprop)\s*=\s*"([^"]+)"', tag, re.I)
        v = re.search(r'content\s*=\s*"([^"]*)"', tag, re.I)
        if k and v:
            out.setdefault(k.group(1).lower(), html.unescape(v.group(1)))
    return out


def text_of(page: str) -> str:
    page = re.sub(r"<(script|style)\b.*?</\1>", " ", page, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", "\n", page)
    t = html.unescape(t)
    return "\n".join(x.strip() for x in t.splitlines() if x.strip())


def brand_of(*texts: str) -> str:
    joined = nfkc(" ".join(texts)).lower()
    for word, brand in BRANDS:
        if nfkc(word).lower() in joined:
            return brand
    return ""


def parse(url: str, page: str) -> dict | None:
    """店舗ページ(Yext の店舗ページ)を読む。国内の店舗でなければ None。"""
    m = metas(page)
    region = nfkc(m.get("addressregion", ""))
    if region not in PREFS and not m.get("geo.region", "").startswith("JP-"):
        return None  # 海外の店舗(サイトマップには海外も入っている)
    txt = text_of(page)
    h1 = re.search(r"<h1\b[^>]*>(.*?)</h1>", page, re.S | re.I)
    name = nfkc(re.sub(r"<[^>]+>", "", html.unescape(h1.group(1)))) if h1 else ""
    if not name:
        name = nfkc(m.get("og:title", "").split("|")[0])
    # 市区の間に空白が入るもの(「大阪市 北区」)は詰める
    addr = nfkc(region + m.get("addresslocality", "").replace(" ", "")
                + m.get("streetaddress", ""))
    tel = ""
    lines = txt.splitlines()
    for i, line in enumerate(lines):
        if line.strip() == "電話番号":
            for nxt in lines[i + 1:i + 4]:
                mt = re.search(r"(0\d{1,4}-\d{1,4}-\d{3,4})", nfkc(nxt))
                if mt:
                    tel = mt.group(1)
                    break
            break
    lat = lon = ""
    try:
        lat = f"{float(m['latitude']):.6f}"
        lon = f"{float(m['longitude']):.6f}"
    except (KeyError, ValueError):
        g = re.match(r"\s*(-?\d+\.\d+)\s*[;,]\s*(-?\d+\.\d+)", m.get("geo.position", ""))
        if g:
            lat, lon = f"{float(g.group(1)):.6f}", f"{float(g.group(2)):.6f}"
    pref = region if region in PREFS else next((p for p in PREFS if addr.startswith(p)), "")
    # 説明文は会社全体の紹介文(丸亀製麺の名前が入る)なので、ブランドは店舗名だけで決める
    brand = brand_of(name)
    return {"会社": COMPANY, "店舗名": name, "住所": addr, "電話番号": tel,
            "都道府県": pref, "ブランド": brand, "緯度": lat, "経度": lon,
            "利用可否": "", "備考": url}


def mark_excluded(row: dict) -> None:
    name = nfkc(row["店舗名"]).translate(_KANJI_NUM)
    for brand, word in EXCLUDED:
        if row["ブランド"] == brand and nfkc(word).translate(_KANJI_NUM) in name:
            row["利用可否"] = "不可"
            row["備考"] = "券売機の店舗のため対象外(公式の株主優待ページ) " + row["備考"]
            return
    for brand, word, why in UNCERTAIN:
        if row["ブランド"] == brand and word in name:
            row["利用可否"] = "要確認"
            row["備考"] = why + " " + row["備考"]
            return
    row["利用可否"] = "可"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dump", default="", help="店舗ページの HTML を先頭 3 件保存する先")
    ap.add_argument("--probe", nargs="*", default=[],
                    help="指定した店舗ページの meta と本文の先頭を data/notes/_probe.txt に書く(調べる用)")
    a = ap.parse_args()

    if a.probe:
        out = []
        for u in a.probe:
            page = get(u) or ""
            out += [f"===== {u}", "--- meta"]
            out += [f"{k} = {v}" for k, v in metas(page).items()]
            out += ["--- text"] + text_of(page).splitlines()[:150]
            out += ["--- parsed", repr(parse(u, page))]
        NOTES.parent.mkdir(parents=True, exist_ok=True)
        Path(ROOT, "data", "notes", "_probe.txt").write_text("\n".join(out), encoding="utf-8")
        return 0

    sm = get(SITEMAP)
    if not sm:
        print("サイトマップを取れませんでした", file=sys.stderr)
        return 1
    urls = sorted(set(re.findall(r"<loc>\s*(https://stores\.toridoll\.com/[^<\s]+)\s*</loc>", sm)))
    urls = [u for u in urls if not re.search(r"/(hidden|global_shops)(/|$)", u)
            and re.fullmatch(BASE + r"/\d+", u)]
    print(f"サイトマップの店舗ページ: {len(urls)} 件")
    if a.limit:
        urls = urls[:a.limit]

    rows, failed = [], []
    overseas = 0
    for i, u in enumerate(urls, 1):
        page = get(u)
        if not page:
            failed.append(u)
            continue
        if a.dump and i <= 3:
            Path(a.dump).mkdir(parents=True, exist_ok=True)
            Path(a.dump, f"{i}.html").write_text(page, encoding="utf-8")
        r = parse(u, page)
        if r is None:
            overseas += 1
            continue
        mark_excluded(r)
        rows.append(r)
        if i % 100 == 0:
            print(f"  {i}/{len(urls)}")

    rows.sort(key=lambda r: (r["ブランド"] or "~", PREFS.index(r["都道府県"])
                             if r["都道府県"] in PREFS else 99, r["住所"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)

    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()
    by_brand: dict[str, int] = {}
    for r in rows:
        by_brand[r["ブランド"] or "(不明)"] = by_brand.get(r["ブランド"] or "(不明)", 0) + 1
    lines = [
        f"取得日: {today}",
        f"店舗一覧の出典: {BASE}/ (サイトマップ {SITEMAP})",
        f"対象ブランド・対象外店舗の出典: {SOURCE_PAGE}",
        f"国内の店舗数: {len(rows)}(海外のため除いた {overseas} 件、取れなかった店舗ページ {len(failed)} 件)",
        f"座標あり: {sum(1 for r in rows if r['緯度'])} 件",
        f"住所なし: {sum(1 for r in rows if not r['住所'])} 件 / 電話なし: {sum(1 for r in rows if not r['電話番号'])} 件",
        f"利用不可: {sum(1 for r in rows if r['利用可否'] == '不可')} 件 / 要確認: {sum(1 for r in rows if r['利用可否'] == '要確認')} 件",
        "ブランド別:",
        *[f"  {b}: {n}" for b, n in sorted(by_brand.items(), key=lambda x: -x[1])],
    ]
    if failed:
        lines += ["取れなかった店舗ページ:", *[f"  {u}" for u in failed]]
    NOTES.parent.mkdir(parents=True, exist_ok=True)
    NOTES.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
