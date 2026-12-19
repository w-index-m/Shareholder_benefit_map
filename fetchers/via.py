"""
fetchers/via.py
ヴィア・ホールディングスの公式「株主割引券」利用可能店舗一覧(PDF)から data/stores/ヴィア.csv を作り直す。

- 出典: 株主優待制度のページ(BENEFIT_URL)にある「株主割引券」ご利用可能店舗一覧(PDF_URL)。
  PDF は都道府県別の表(会社名・ブランド名・店舗名・住所・TEL)。表の見出しの位置で列を分ける。
- PDF に載っている店はすべて「可」。券売機設置店舗・テイクアウトは対象外(notes に書く)。
- 緯度経度は scripts/geocode.py(国土地理院 → Nominatim、控えは data/geocode_cache.csv)。
- アクセスは優待のページと PDF の 2 件だけ(2 秒あける)。PDF の場所は優待のページのリンクから探す。robots.txt は「Allow: /」。

使い方:
    python fetchers/via.py                 # PDF を取得して作り直す
    python fetchers/via.py --pdf 手元.pdf   # 手元の PDF を使う
    python fetchers/via.py --no-geocode    # 緯度経度は控えにある分だけ
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from store_data import (COMPANY_COLUMNS, COMPANIES_CSV, DATA_DIR, PREFS,  # noqa: E402
                        STORE_COLUMNS, STORES_DIR, read_csv, write_csv)

COMPANY = "ヴィア"
OFFICIAL_NAME = "ヴィア・ホールディングス"
BENEFIT_URL = "https://www.via-hd.co.jp/ir/shareholders/"
PDF_URL = "https://www.via-hd.co.jp/ir/pdf/20260601_01.pdf"
UA = "ShareholderBenefitMap/7.0 (+https://github.com/w-index-m/shareholder_benefit_map)"
JST = dt.timezone(dt.timedelta(hours=9))


def nfkc(s: str) -> str:
    return unicodedata.normalize("NFKC", s).strip()


def parse(data: bytes) -> tuple[list[dict], dict]:
    """PDF の表(枠線つき)を読む。1 行 = [通し番号, 会社名, ブランド名, 店舗名, 住所, TEL]。"""
    stores, notes, as_of = [], [], ""
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            text = nfkc(page.extract_text() or "")
            m = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日現在", text)
            if m and not as_of:
                as_of = f"{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}"
            for line in text.splitlines():
                if line.startswith("●") and line not in notes:
                    notes.append(line)
            for table in page.extract_tables():
                for row in table:
                    cells = [nfkc(c or "").replace("\n", "") for c in row]
                    if len(cells) < 6 or not re.fullmatch(r"\d+", cells[0]):
                        continue
                    no, co, brand, name, addr, tel = cells[:6]
                    addr = addr.replace(" ", "")
                    pref = next((p for p in PREFS if addr.startswith(p)), "")
                    stores.append({
                        "会社": COMPANY,
                        "店舗名": f"{brand} {name}".strip(),
                        "住所": addr[len(pref):],
                        "電話番号": tel.replace(" ", ""),
                        "都道府県": pref,
                        "ブランド": brand,
                        "緯度": "", "経度": "",
                        "利用可否": "可",
                        "備考": "",
                        "_no": int(no), "_co": co,
                    })
    return stores, {"as_of": as_of, "notes": notes}


def find_pdf_url(page_html: str) -> str:
    """優待のページから「株主割引券」ご利用可能店舗一覧の PDF を探す(無ければ PDF_URL)。"""
    m = re.search(r'href="([^"]+\.pdf)"[^>]*>[^<]*「株主割引券」ご利用可能店舗一覧', page_html)
    return urllib.parse.urljoin(BENEFIT_URL, m.group(1)) if m else PDF_URL


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf")
    ap.add_argument("--no-geocode", action="store_true")
    a = ap.parse_args()
    pdf_url = PDF_URL
    if a.pdf:
        data = Path(a.pdf).read_bytes()
    else:
        try:
            pdf_url = find_pdf_url(get(BENEFIT_URL).decode("utf-8", "ignore"))
        except Exception as e:
            print(f"優待のページを読めないので既定の PDF を使う: {e}")
        time.sleep(2)
        data = get(pdf_url)
        print(f"PDF: {pdf_url}")
    stores, meta = parse(data)
    nos = [s.pop("_no") for s in stores]
    bad = [s for s in stores if not (s["都道府県"] and s["電話番号"] and s["ブランド"])]
    print(f"基準日 {meta['as_of']}  店舗 {len(stores)} 件  通し番号の最大 {max(nos)}  読み取りの怪しい行 {len(bad)}")
    for s in bad:
        print("  ⚠", s)
    if not stores or len(stores) != max(nos) or bad:
        sys.exit("読み取りが合わないので CSV は変えません")
    for s in stores:
        s.pop("_co")

    from geocode import Geocoder, key_of
    g = Geocoder()
    got = 0
    for i, s in enumerate(stores, 1):
        if a.no_geocode:
            hit = g.cache.get(key_of(s["都道府県"], s["住所"]))
            s["緯度"], s["経度"] = (hit["緯度"], hit["経度"]) if hit else ("", "")
        else:
            s["緯度"], s["経度"] = g.lookup(s["都道府県"], s["住所"])
        got += bool(s["緯度"])
        if i % 50 == 0:
            print(f"  緯度経度 {i}/{len(stores)}")
    if not a.no_geocode:
        g.save()
    print(f"緯度経度あり {got}/{len(stores)}")

    write_csv(STORES_DIR / f"{COMPANY}.csv", stores, STORE_COLUMNS)
    notes = [f"出典: {pdf_url}({BENEFIT_URL})", f"基準日: {meta['as_of']}"] + meta["notes"] + [
        "テイクアウトではご利用いただけません(公式の「よくあるお問合せ」)。",
        "1 回のご飲食代金 1,000 円(税込)ごとに 1 枚(500 円割引)。ジェフグルメカード以外の割引との併用不可。",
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
