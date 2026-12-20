"""
fetchers/kichiri.py
きちりホールディングスの公式「株主ご優待 対象店舗一覧」(PDF)から data/stores/きちり.csv を作り直す。

- 出典: 株主優待のページ(BENEFIT_URL)が案内する対象店舗一覧(PDF_URL)。1 ページの縦長の表で、
  1 行 = [<地域 または ブランド>] 店名 住所 電話番号。
- 前半はブランドのロゴ(KICHIRI・Anchor Point・VEGEGO・Plataran・かつゑもん)ごとの段で、<> は地域。
  ロゴは文字ではなく図形なので、左の列の図形のかたまりの位置で段を分け、LOGO_BRANDS の名前を当てる。
  ロゴの数が変わったら、読み違えないように止める(LOGO_BRANDS を直す)。
- 後半「その他の対象店舗」は <> がブランド名で、次の <> までの店はそのブランド。
- PDF に載っている店はすべて「可」(国内・店内飲食のみ。デリバリー・テイクアウトの事前決済は不可)。
- 緯度経度は scripts/geocode.py(国土地理院 → Nominatim、控えは data/geocode_cache.csv)。
- アクセスは PDF の 1 件だけ。
- companies.csv の店舗一覧URL は優待のページ(PDF ではない)にする。PDF の URL だと
  scripts/build_stores.py が汎用の読み取りで作り直してしまうため。

使い方:
    python fetchers/kichiri.py                 # PDF を取得して作り直す
    python fetchers/kichiri.py --pdf 手元.pdf   # 手元の PDF を使う
    python fetchers/kichiri.py --no-geocode    # 緯度経度は控えにある分だけ
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from store_data import (COMPANY_COLUMNS, COMPANIES_CSV, DATA_DIR, PREFS,  # noqa: E402
                        STORE_COLUMNS, STORES_DIR, read_csv, write_csv)

COMPANY = "きちり"
OFFICIAL_NAME = "きちりホールディングス(KICHIRI・いしがまやハンバーグ ほか)"
BENEFIT_URL = "https://www.kichiri.co.jp/ir/yutai2/"
PDF_URL = "https://www.kichiri.co.jp/ir/pdf/shopyutai.pdf"
UA = "ShareholderBenefitMap/7.0 (+https://github.com/w-index-m/shareholder_benefit_map)"
JST = dt.timezone(dt.timedelta(hours=9))

# 前半のロゴ(上から順)。2026-06-18 時点の PDF で目で確かめた。
LOGO_BRANDS = ["KICHIRI", "KICHIRI", "Anchor Point", "VEGEGO", "Plataran", "かつゑもん"]
BRAND_ALIASES = {"長野県 長寿食堂": "長寿食堂"}
LEFT_X = 95        # ロゴ・地域・ブランドの列の右端(pt)
PHONE = r"(0\d{1,4}-\d{1,4}-\d{3,4})"


def nfkc(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s)).strip()


def logo_tops(page) -> list[float]:
    """左の列の図形(ロゴ)のかたまりの上端。罫線・ページ下の印は除く。"""
    objs = sorted((o["top"], o["bottom"]) for k in ("rects", "curves")
                  for o in getattr(page, k) if o["x1"] < LEFT_X)
    groups: list[list[float]] = []
    for top, bottom in objs:
        if groups and top < groups[-1][1] + 3:
            groups[-1][1] = max(groups[-1][1], bottom)
        else:
            groups.append([top, bottom])
    return [g[0] for g in groups if g[1] - g[0] >= 8]   # 小さい点(凡例の●など)は除く


def split_line(text: str):
    """「[<x>] 店名 住所 電話」を分ける。住所は最初に出てくる都道府県名から。"""
    bracket = ""
    m = re.match(r"<([^>]+)>\s*", text)
    if m:
        bracket, text = nfkc(m.group(1)), text[m.end():]
    tel = ""
    m = re.search(PHONE + r"$", text)
    if m:
        tel, text = m.group(1), text[:m.start()].strip()
    hits = [(text.find(p), p) for p in PREFS if p in text]
    if not hits:
        return None
    i, pref = min(hits)
    name, addr = text[:i].strip(), text[i + len(pref):].strip()
    return bracket, name, pref, addr, tel


def parse(data: bytes) -> tuple[list[dict], dict, list[str]]:
    stores, bad, as_of = [], [], ""
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            tops = logo_tops(page)
            in_other, brand = False, ""
            if tops and len(tops) != len(LOGO_BRANDS):
                raise SystemExit(f"ロゴの数が {len(tops)}(想定 {len(LOGO_BRANDS)})。LOGO_BRANDS を確かめてください")
            for ln in page.extract_text_lines():
                text = nfkc(ln["text"])
                m = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日時点", text)
                if m and not as_of:
                    as_of = f"{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}"
                if text.startswith("その他の対象店舗"):
                    in_other, brand = True, ""
                    continue
                text = re.sub(r"^(関西|関東)エリア\s*", "", text)
                if not text or text.startswith(("対象店舗一覧", "※")):
                    continue
                r = split_line(text)
                if r is None:
                    bad.append(text)
                    continue
                bracket, name, pref, addr, tel = r
                if in_other:
                    if bracket:
                        brand = BRAND_ALIASES.get(bracket, bracket)
                    b = brand
                else:
                    idx = [i for i, t in enumerate(tops) if t <= ln["top"] + 8]
                    b = LOGO_BRANDS[idx[-1]] if idx else ""
                if not (b and name and tel):
                    bad.append(text)
                    continue
                stores.append({
                    "会社": COMPANY, "店舗名": f"{b} {name}", "住所": addr, "電話番号": tel,
                    "都道府県": pref, "ブランド": b, "緯度": "", "経度": "",
                    "利用可否": "可", "備考": "",
                })
    return stores, {"as_of": as_of}, bad


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf")
    ap.add_argument("--no-geocode", action="store_true")
    ap.add_argument("--min", type=int, default=80, help="これより少なければ読み違いとみなして止める")
    a = ap.parse_args()
    data = Path(a.pdf).read_bytes() if a.pdf else get(PDF_URL)
    stores, meta, bad = parse(data)
    # 件数だけ出す(店名・住所はログに出さない)
    print(f"基準日 {meta['as_of']}  店舗 {len(stores)} 件  読み取れなかった行 {len(bad)} 行")
    if bad or len(stores) < a.min or not meta["as_of"]:
        sys.exit("読み取りが合わないので CSV は変えません")

    from geocode import Geocoder, key_of
    g = Geocoder()
    got = 0
    for s in stores:
        if a.no_geocode:
            hit = g.cache.get(key_of(s["都道府県"], s["住所"]))
            s["緯度"], s["経度"] = (hit["緯度"], hit["経度"]) if hit else ("", "")
        else:
            s["緯度"], s["経度"] = g.lookup(s["都道府県"], s["住所"])
        got += bool(s["緯度"])
    if not a.no_geocode:
        g.save()
    print(f"緯度経度あり {got}/{len(stores)}")

    write_csv(STORES_DIR / f"{COMPANY}.csv", stores, STORE_COLUMNS)
    notes = [
        f"出典: {PDF_URL}({BENEFIT_URL})",
        f"基準日: {meta['as_of']}",
        "優待: 食事券 1 枚 1,500 円。100 株で年 2 枚、500 株で年 12 枚、1,000 株で年 26 枚(12 月末・6 月末)。"
        "500 株以上を続けて持つと枚数が増える(継続保有株主優遇制度)。",
        "使える店: 当社グループの国内店舗での店内飲食のみ。1 回の会計で何枚でも使え、ほかの割引とも併用できる。",
        "使えない: デリバリー、テイクアウトの事前決済、ネット販売。"
        "LUCUA FOOD HALL『キッチン&マーケット』内・ハシゴバルピンチョ・ローマ商店・グリルデミ玉・FLDK は対象外。",
        "店は随時変わるため、行く前に公式の一覧で確かめてください。",
    ]
    (DATA_DIR / "notes").mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "notes" / f"{COMPANY}.txt").write_text("\n".join(notes) + "\n", encoding="utf-8")

    companies = read_csv(COMPANIES_CSV)
    row = next((c for c in companies if c["会社"] == COMPANY), None)
    if row is None:
        row = {k: "" for k in COMPANY_COLUMNS}
        companies.append(row)
    row.update({"会社": COMPANY, "正式名称": OFFICIAL_NAME, "店舗一覧URL": BENEFIT_URL,
                "基準日": meta["as_of"], "店舗数": str(len(stores)),
                "更新日": dt.datetime.now(JST).strftime("%Y-%m-%d"), "公開": "可"})
    write_csv(COMPANIES_CSV, companies, COMPANY_COLUMNS)


if __name__ == "__main__":
    main()
