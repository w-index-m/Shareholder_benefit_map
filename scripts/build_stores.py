"""
scripts/build_stores.py
data/companies.csv に並んだ会社ごとに、店舗一覧 PDF を読んで data/stores/<会社>.csv を作り直す。

使い方:
    python scripts/build_stores.py                 # 全社(PDF は URL から取得、緯度経度も計算)
    python scripts/build_stores.py --company クリレス
    python scripts/build_stores.py --company クリレス --pdf pdfs/手元の.pdf   # 手元の PDF を使う
    python scripts/build_stores.py --no-geocode    # 緯度経度は計算しない(控えにある分だけ入れる)

PDF 上の電話番号の数と、抜き出した店舗の数が合わないときは警告を出す。
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pdf_parser import parse_pdf_bytes  # noqa: E402
from store_data import (COMPANY_COLUMNS, COMPANIES_CSV, DATA_DIR, STORE_COLUMNS,  # noqa: E402
                        STORES_DIR, is_public, read_csv, write_csv)

JST = dt.timezone(dt.timedelta(hours=9))


def download(url: str) -> bytes:
    parts = urllib.parse.urlsplit(url)
    path = urllib.parse.quote(urllib.parse.unquote(parts.path))  # 日本語のファイル名に対応
    url = urllib.parse.urlunsplit((parts.scheme, parts.netloc, path, parts.query, ""))
    req = urllib.request.Request(url, headers={"User-Agent": "ShareholderBenefitMap/7.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def build_company(company: dict, pdf_path: str | None, geocoder) -> bool:
    name = company["会社"]
    print(f"== {name} ==")
    if pdf_path:
        data = Path(pdf_path).read_bytes()
        source = pdf_path
    else:
        data = download(company["店舗一覧URL"])
        source = company["店舗一覧URL"]
    stores, meta = parse_pdf_bytes(data, name)
    if not stores:
        print(f"  店舗を読み取れませんでした({source})。CSV は変えません。")
        return False

    print(f"  基準日: {meta['as_of'] or '(読み取れず)'}  店舗: {len(stores)} 件  "
          f"PDF 上の電話番号: {meta['tel_count']} 個")
    if meta["tel_count"] != len(stores):
        print("  ⚠ 店舗数と電話番号の数が合いません。読み取りを確かめてください。")
    print(f"  注記の利用不可: {meta['excluded_entries']} 項目"
          f"(うち一覧に載っていない店: {len(meta['excluded_unmatched'])})")

    out = STORES_DIR / f"{name}.csv"
    old = read_csv(out)
    old_keys = {(r["店舗名"], r["住所"]) for r in old}
    new_keys = {(s["店舗名"], s["住所"]) for s in stores}
    print(f"  前回との差: 増 {len(new_keys - old_keys)} / 減 {len(old_keys - new_keys)}")

    got = 0
    for i, s in enumerate(stores, 1):
        if geocoder:
            s["緯度"], s["経度"] = geocoder.lookup(s["都道府県"], s["住所"])
        got += bool(s.get("緯度"))
        if geocoder and i % 100 == 0:
            print(f"  緯度経度: {i}/{len(stores)}")
    print(f"  緯度経度あり: {got}/{len(stores)} 件")

    write_csv(out, stores, STORE_COLUMNS)
    notes = DATA_DIR / "notes" / f"{name}.txt"
    notes.parent.mkdir(parents=True, exist_ok=True)
    notes.write_text("\n".join(meta["notes"]) + "\n", encoding="utf-8")

    company["基準日"] = meta["as_of"] or company.get("基準日", "")
    company["店舗数"] = str(len(stores))
    company["更新日"] = dt.datetime.now(JST).strftime("%Y-%m-%d")
    return True


def _is_pdf(url: str) -> bool:
    return urllib.parse.urlsplit(url).path.lower().endswith(".pdf")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--company", help="この会社だけ作り直す(companies.csv の「会社」)")
    ap.add_argument("--pdf", help="URL の代わりに手元の PDF を使う(--company と一緒に)")
    ap.add_argument("--no-geocode", action="store_true", help="緯度経度を新しく問い合わせない")
    ap.add_argument("--retry-missing", action="store_true", help="前回見つからなかった住所も問い合わせ直す")
    a = ap.parse_args()
    if a.pdf and not a.company:
        ap.error("--pdf は --company と一緒に指定してください")

    companies = read_csv(COMPANIES_CSV)
    targets = [c for c in companies if not a.company or c["会社"] == a.company]
    if not targets:
        ap.error(f"companies.csv に「{a.company}」がありません")
    private = [c["会社"] for c in targets if not is_public(c)]
    if private:
        # 規約で転載が禁じられている会社は、リポジトリに CSV を作らない
        print(f"公開「不可」なので飛ばす: {', '.join(private)}(README の「公開できない会社」)")
        targets = [c for c in targets if is_public(c)]
    if not a.pdf:
        # 店舗一覧が PDF でない会社(Web の店舗検索から取る会社)は fetchers/ のスクリプトが作る
        web = [c["会社"] for c in targets if not _is_pdf(c["店舗一覧URL"])]
        if web:
            print(f"PDF ではないので飛ばす: {', '.join(web)}(fetchers/ のスクリプトで作る)")
        targets = [c for c in targets if _is_pdf(c["店舗一覧URL"])]

    geocoder = None
    cache_only = None
    from geocode import Geocoder  # scripts/ が sys.path の先頭にある
    if a.no_geocode:
        cache_only = Geocoder()
    else:
        geocoder = Geocoder(retry_missing=a.retry_missing)

    ok = True
    for c in targets:
        try:
            if cache_only:  # 控えにある分だけ入れる
                class _CacheOnly:
                    def lookup(self, pref, addr):
                        from geocode import key_of
                        r = cache_only.cache.get(key_of(pref, addr))
                        return (r["緯度"], r["経度"]) if r else ("", "")
                ok &= build_company(c, a.pdf, _CacheOnly())
            else:
                ok &= build_company(c, a.pdf, geocoder)
        except Exception as e:
            print(f"  ✗ {c['会社']}: {e}")
            ok = False
        if geocoder:
            geocoder.save()

    write_csv(COMPANIES_CSV, companies, COMPANY_COLUMNS)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
