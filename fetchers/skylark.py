"""
fetchers/skylark.py
すかいらーく優待券の店舗検索(https://store-info.skylark.co.jp/yutaiken/)が読む店舗データから、
指定した都道府県の店舗を集めて data/stores/すかいらーく.csv を作り直す。

- 店舗データは店舗検索の画面が使う API(/api/point/<geohash>/)から、地図のマス目ごとに取る。
  緯度経度・住所・電話番号は API の値をそのまま使う(住所からの緯度経度の推定はしない)。
- 優待券が使えるかは、公式の優待ページ(BENEFIT_URL)の決まりで判断する:
  使えない会社(しんぱち・フロジャポン)の店は入れない。対象ブランドは店舗検索の画面の設定(selected_markers)。
  ニラックス(一部店舗を除く)は公式の利用可能店舗 PDF(NILAX_PDF)に電話番号があれば「可」、無ければ「要確認」。
  開店前の店は「要確認」(備考にオープン予定日)。閉店日を過ぎた店・削除された店は入れない。
- アクセスは 1 件ずつ、既定で 2 秒あける。robots.txt は「Allow: /」。

使い方:
    python fetchers/skylark.py                 # 東京都・神奈川県
    python fetchers/skylark.py --dump          # 調べた中身を fetchers/_discover/skylark.txt に書く
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import io
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from store_data import (COMPANY_COLUMNS, COMPANIES_CSV, DATA_DIR, PREFS,  # noqa: E402
                        STORE_COLUMNS, STORES_DIR, read_csv, write_csv)

COMPANY = "すかいらーく"
OFFICIAL_NAME = "すかいらーくホールディングス"
BASE = "https://store-info.skylark.co.jp"
SEARCH_URL = BASE + "/yutaiken/"
BENEFIT_URL = "https://corp.skylark.co.jp/ir/stock/incentive/"
NILAX_PDF = "https://corp.skylark.co.jp/Portals/0/images/ir/stock/incentive/img_Nilax_261215.pdf"
USER_AGENT = "ShareholderBenefitMap/7.0 (store list; 1 req per 2s)"
JST = dt.timezone(dt.timedelta(hours=9))
DUMP = Path(__file__).resolve().parent / "_discover" / "skylark.txt"

# 都道府県ごとの範囲(緯度の下・上、経度の下・上)。島しょ部は含めない。
BOXES = {
    "東京都": (35.48, 35.90, 138.94, 139.93),
    "神奈川県": (35.12, 35.68, 138.91, 139.80),
}
# 店舗データの「カテゴリ」の頭 2 桁は会社: 01 すかいらーく、02 ニラックス(0201 はむさしの森珈琲)、
# 03 フロジャポン、04 トマトアンドアソシエイツ、05 資さん、06 しんぱち
NG_CATEGORY = ("03", "06")          # 公式の優待ページで対象外の会社(この一覧には入れない)
SUKESAN_CATEGORY = "05"             # 公式の優待ページでは対象。優待券の店舗検索には出ていない
NOTE_SUKESAN = "公式の優待ページでは対象。優待券の店舗検索の画面には出ていない"
NOTE_NILAX = "ニラックスの店。公式の利用可能店舗一覧に見つからないため要確認"
NOTE_OTHER = "優待券の店舗検索の対象ブランドに入っていないため要確認"

_last = 0.0
_B32 = "0123456789bcdefghjkmnpqrstuvwxyz"


def fetch(url: str, interval: float, binary: bool = False):
    global _last
    d = time.monotonic() - _last
    if d < interval:
        time.sleep(interval - d)
    _last = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Referer": SEARCH_URL})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
                return data if binary else data.decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            print(f"  [fetch] {url}: HTTP {e.code}", file=sys.stderr)
            if e.code == 404:
                break
        except Exception as e:
            print(f"  [fetch] {url}: {e} ({attempt + 1}/3)", file=sys.stderr)
        time.sleep(5 * (attempt + 1))
    return b"" if binary else ""


def geohash_box(gh: str):
    lat, lon, even = [-90.0, 90.0], [-180.0, 180.0], True
    for ch in gh:
        v = _B32.index(ch)
        for bit in (16, 8, 4, 2, 1):
            rng = lon if even else lat
            mid = (rng[0] + rng[1]) / 2
            if v & bit:
                rng[0] = mid
            else:
                rng[1] = mid
            even = not even
    return lat[0], lat[1], lon[0], lon[1]


def cells_for(box, precision: int) -> list[str]:
    """box に重なる geohash のマス目。"""
    out, frontier = [], [""]
    for _ in range(precision):
        nxt = []
        for g in frontier:
            for ch in _B32:
                a, b, c, d = geohash_box(g + ch)
                if b >= box[0] and a <= box[1] and d >= box[2] and c <= box[3]:
                    nxt.append(g + ch)
        frontier = nxt
    out.extend(frontier)
    return out


def load_config(interval: float) -> dict:
    page = fetch(SEARCH_URL, interval)
    i = page.find("const storelocator =")
    if i < 0:
        return {}
    try:
        cfg, _ = json.JSONDecoder().raw_decode(page[i + len("const storelocator ="):].lstrip())
        return cfg
    except Exception as e:
        print(f"  [config] {e}", file=sys.stderr)
        return {}


def points(cells: list[str], interval: float, dump: list[str]) -> dict:
    found: dict[str, dict] = {}
    queue = list(cells)
    while queue:
        g = queue.pop(0)
        body = fetch(f"{BASE}/api/point/{g}/", interval)
        try:
            items = json.loads(body).get("items", []) if body else []
        except Exception:
            items = []
        dump.append(f"  cell {g}: {len(items)} 件")
        # 件数に上限がありそうなら細かいマス目に分けて取り直す
        if len(items) >= 500 and len(g) < 6:
            queue.extend(g + ch for ch in _B32)
            continue
        for it in items:
            found[str(it.get("id") or it.get("key"))] = it
    return found


def nilax_phones(interval: float, dump: list[str]) -> list[str]:
    data = fetch(NILAX_PDF, interval, binary=True)
    if not data:
        dump.append("ニラックス PDF: 取れず")
        return []
    try:
        import pdfplumber
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            text = "\n".join(p.extract_text() or "" for p in pdf.pages)
    except Exception as e:
        dump.append(f"ニラックス PDF: 読めず {e}")
        return []
    dump.append("ニラックス PDF の文字(先頭 4000 字):\n" + text[:4000])
    phones = {re.sub(r"\D", "", m) for m in re.findall(r"0\d{1,4}-\d{1,4}-\d{3,4}", unicodedata.normalize("NFKC", text))}
    dump.append(f"ニラックス PDF の電話番号: {len(phones)} 件")
    return sorted(phones)


def norm(s: str) -> str:
    return unicodedata.normalize("NFKC", s or "").replace("\u3000", " ").strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefs", nargs="+", default=["東京都", "神奈川県"])
    ap.add_argument("--interval", type=float, default=2.0)
    ap.add_argument("--precision", type=int, default=4)
    ap.add_argument("--dump", action="store_true")
    a = ap.parse_args()
    dump: list[str] = []
    today = dt.datetime.now(JST).date()

    cfg = load_config(a.interval)
    if a.dump:
        dump.append("===== CONFIG KEYS: " + ", ".join(cfg.keys()))
        for k, v in cfg.items():
            if k != "colors":
                dump.append(f"  {k} = {json.dumps(v, ensure_ascii=False)[:3000]}")

    cells: list[str] = []
    for p in a.prefs:
        for g in cells_for(BOXES[p], a.precision):
            if g not in cells:
                cells.append(g)
    print(f"マス目: {len(cells)}")
    dump.append(f"===== CELLS {len(cells)}")
    raw = points(cells, a.interval, dump)
    print(f"API の店舗: {len(raw)} 件")
    if not raw:
        print("店舗が取れません。API の形が変わった可能性があります。")
        if a.dump:
            DUMP.parent.mkdir(exist_ok=True)
            DUMP.write_text("\n".join(dump), encoding="utf-8")
        sys.exit(1)

    nilax = nilax_phones(a.interval, dump)
    stores, cats, skipped = [], collections.Counter(), collections.Counter()
    # 優待券の店舗検索の画面が出すマーカー(カテゴリ)= 公式の対象ブランド
    yutai = {str(m) for m in cfg.get("selected_markers", [])}
    print(f"優待券の店舗検索の対象カテゴリ: {len(yutai)}")
    for it in raw.values():
        ef = it.get("extra_fields") or {}
        addr = norm(it.get("address"))
        pref = next((p for p in PREFS if addr.startswith(p)), "")
        if pref not in a.prefs:
            continue
        if it.get("is_active") is False or str(ef.get("削除フラグ") or "0") == "1":
            continue
        close = (ef.get("閉店日データ") or "").replace(".", "-")
        if re.match(r"\d{4}-\d{2}-\d{2}$", close) and close < today.isoformat():
            continue
        name = norm(it.get("name"))
        brand = name.split(" ")[0] if " " in name else name
        cats[(ef.get("会社コード"), ef.get("カテゴリ"), brand)] += 1
        cat = str(ef.get("カテゴリ") or "")
        if cat[:2] in NG_CATEGORY:
            skipped[brand] += 1
            continue
        ok, note = "可", ""
        if cat[:2] == SUKESAN_CATEGORY:
            note = NOTE_SUKESAN
        elif yutai and cat not in yutai:
            ok, note = "要確認", NOTE_OTHER
        elif cat[:2] == "02" and cat != "0201":
            tel = re.sub(r"\D", "", norm(ef.get("電話番号")))
            if not nilax or tel not in nilax:
                ok, note = "要確認", NOTE_NILAX
        opening = (ef.get("オープン日") or "")[:10]
        if re.match(r"\d{4}-\d{2}-\d{2}$", opening) and opening > today.isoformat():
            ok, note = ("要確認" if ok == "可" else ok), (f"{opening} オープン予定 " + note).strip()
        stores.append({
            "会社": COMPANY, "店舗名": name, "住所": addr[len(pref):].strip(),
            "電話番号": norm(ef.get("電話番号")), "都道府県": pref, "ブランド": brand,
            "緯度": f"{float(it['latitude']):.6f}" if it.get("latitude") else "",
            "経度": f"{float(it['longitude']):.6f}" if it.get("longitude") else "",
            "利用可否": ok, "備考": note,
        })

    if a.dump:
        dump.append("===== 会社コード, カテゴリ, ブランド -> 件数")
        dump += [f"  {k}: {v}" for k, v in sorted(cats.items(), key=lambda x: (str(x[0][0]), str(x[0][1])))]
        sample = next(iter(raw.values()))
        dump.append("===== 1 件目の extra_fields のキー: " + ", ".join((sample.get("extra_fields") or {}).keys()))
        DUMP.parent.mkdir(exist_ok=True)
        DUMP.write_text("\n".join(dump), encoding="utf-8")

    stores.sort(key=lambda s: (s["都道府県"], s["ブランド"], s["住所"]))
    write_csv(STORES_DIR / f"{COMPANY}.csv", stores, STORE_COLUMNS)
    c = collections.Counter((s["都道府県"], s["利用可否"]) for s in stores)
    print("件数: " + ", ".join(f"{k[0]} {k[1]} {v}" for k, v in sorted(c.items())))
    by_brand = collections.Counter(s["ブランド"] for s in stores)
    notes = DATA_DIR / "notes" / f"{COMPANY}.txt"
    notes.parent.mkdir(parents=True, exist_ok=True)
    notes.write_text("\n".join([
        f"出典: すかいらーく優待券 店舗検索 {SEARCH_URL} (画面が使う API {BASE}/api/point/<geohash>/)",
        f"取得日: {today}  対象: {', '.join(a.prefs)}(島しょ部を除く)",
        "件数: " + ", ".join(f"{k[0]} {k[1]} {v}" for k, v in sorted(c.items())),
        "対象外の会社の店として入れなかったもの: " + (", ".join(f"{k} {v}" for k, v in skipped.most_common()) or "なし"),
        "ブランド別: " + ", ".join(f"{k} {v}" for k, v in by_brand.most_common()),
        f"優待の決まり: {BENEFIT_URL}",
        "・対象: すかいらーくレストランツ/ファミリーダイニング各ブランド、ニラックス(一部店舗を除く)、"
        "トマトアンドアソシエイツ、資さん",
        "・対象外: しんぱち、フロジャポン、Shin-Shin の店。売店・宅配・通販",
        f"・ニラックスの利用可能店舗: {NILAX_PDF}",
        "・資さんは公式の優待ページで対象だが、優待券の店舗検索の画面には出ていない(備考に記載)",
        "・ニラックスの店は、利用可能店舗一覧 PDF に電話番号があれば「可」、無ければ「要確認」",
        "・開店前の店は「要確認」、備考にオープン予定日",
        "緯度経度: 店舗検索の API の値",
    ]) + "\n", encoding="utf-8")

    companies = read_csv(COMPANIES_CSV)
    row = next((x for x in companies if x["会社"] == COMPANY), None)
    if not row:
        row = {"会社": COMPANY}
        companies.append(row)
    row.update({"正式名称": OFFICIAL_NAME, "店舗一覧URL": SEARCH_URL, "基準日": today.isoformat(),
                "店舗数": str(len(stores)), "更新日": today.isoformat()})
    write_csv(COMPANIES_CSV, companies, COMPANY_COLUMNS)


if __name__ == "__main__":
    main()
