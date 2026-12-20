"""
fetchers/komeda.py
コメダ公式の店舗検索(https://www.komeda.co.jp/shop/)の画面が読む API から、国内の全店舗を集めて
data/private/コメダ.csv(自分用、.gitignore 済み)を作る。

コメダの「ご利用にあたって」(https://www.komeda.co.jp/guide/)が、サイトに載っている文章・写真等のデータを
無断で使用・複製・転載することを禁じているので、companies.csv では 公開=不可。店舗 CSV はリポジトリに置かない。

- 店舗の一覧: https://eu.komeda.co.jp/v1/hp/shop?brand_type=<ブランド>&all=true
- 店舗ごとの詳細: https://eu.komeda.co.jp/v1/hp/shop/<id>(住所・電話番号・緯度経度・支払方法)
  緯度経度は API の値をそのまま使う(住所からの推定はしない)。
- 優待(KOMECA へのチャージ)が使えるかは、公式の優待 FAQ(BENEFIT_FAQ)の決まりで判断する:
  「KOMECA取扱店」で使える。店舗検索の支払方法(207-4)に「コメカ」「モバイルコメカ」があれば「可」、
  支払方法が載っていて無ければ「不可」、支払方法が載っていなければ「要確認」。
- 海外の店(brand_type 8)と、住所の無い見本の店(「営業テスト」など)は入れない。
- アクセスは 1 件ずつ、既定で 2 秒あける。robots.txt は無い(404)。

使い方:
    python fetchers/komeda.py
    python fetchers/komeda.py --limit 20 --dump   # 試しに 20 件。1 件目の詳細を fetchers/_discover/komeda/ に書く
国内約 1,090 店を 2 秒おきに取るので、全部で約 40 分。
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from store_data import PREFS, PRIVATE_DIR, STORE_COLUMNS, write_csv  # noqa: E402

COMPANY = "コメダ"
OFFICIAL_NAME = "コメダホールディングス"
SEARCH_URL = "https://www.komeda.co.jp/shop/"
API = "https://eu.komeda.co.jp"
BENEFIT_FAQ = "https://komeda-holdings.co.jp/ir/pdf/20260513_komeca_faq.pdf"
USER_AGENT = "ShareholderBenefitMap/7.0 (store list; 1 req per 2s)"
JST = dt.timezone(dt.timedelta(hours=9))
DUMP = Path(__file__).resolve().parent / "_discover" / "komeda"
OVERSEAS = {"8"}
PAY_FIELD = "207-4"
KOMECA_VALUES = {"19", "24"}      # コメカ、モバイルコメカ
NOTE_NG = "公式の店舗検索の支払方法にコメカが無い(KOMECA取扱店ではない)"
NOTE_UNKNOWN = "公式の店舗検索に支払方法が載っていないため要確認"


def norm(s) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(s or ""))).strip()


class Api:
    def __init__(self, interval: float):
        self.interval, self.last = interval, 0.0

    def get(self, path, params=None):
        d = time.monotonic() - self.last
        if d < self.interval:
            time.sleep(self.interval - d)
        q = urllib.parse.urlencode(params or {}, doseq=True)
        url = f"{API}{path}" + (f"?{q}" if q else "")
        req = urllib.request.Request(url, headers={
            "User-Agent": USER_AGENT, "Accept": "application/json",
            "Origin": "https://www.komeda.co.jp", "Referer": SEARCH_URL})
        try:
            for i in range(3):
                try:
                    with urllib.request.urlopen(req, timeout=30) as r:
                        return json.loads(r.read().decode("utf-8"))
                except Exception as e:
                    print(f"  {url}: {e} ({i + 1}/3)", file=sys.stderr)
                    time.sleep(5 * (i + 1))
            return None
        finally:
            self.last = time.monotonic()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=float, default=2.0)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dump", action="store_true")
    a = ap.parse_args()
    api = Api(a.interval)
    today = dt.datetime.now(JST).date()

    meta = api.get("/v1/hp/shop-meta-data") or {}
    brands = {}
    for f in meta.get("fields", []):
        if f.get("name") == "brand_type":
            brands = {str(v.get("id")): norm(v.get("display_name")) for v in f.get("values", [])}
    if not brands:
        sys.exit("ブランドの一覧が取れなかった")

    ids = []
    for b, bname in brands.items():
        if b in OVERSEAS:
            continue
        res = api.get("/v1/hp/shop", {"brand_type": b, "all": "true"}) or {}
        items = res.get("items") or []
        print(f"{bname}: {len(items)} / total {res.get('total')}")
        ids += [(b, bname, it["id"]) for it in items]
    if a.limit:
        ids = ids[:a.limit]

    stores, missing, skipped, by = [], [], [], collections.Counter()
    for n, (b, bname, sid) in enumerate(ids, 1):
        d = api.get(f"/v1/hp/shop/{sid}")
        shop = (d or {}).get("shop")
        if not shop:
            missing.append(f"{bname} id={sid}")
            continue
        if a.dump and n == 1:
            DUMP.mkdir(parents=True, exist_ok=True)
            (DUMP / "detail_sample.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        addr = norm(shop.get("address"))
        pref = next((p for p in PREFS if addr.startswith(p)), "")
        if not pref:   # 「営業テスト」「表示サンプル店舗」など住所の無い見本の店
            skipped.append(norm(shop.get("name")))
            continue
        pays = None
        for det in shop.get("details") or []:
            if str(det.get("id")) == PAY_FIELD:
                pays = {str(v) for v in det.get("values") or []}
        if pays is None:
            ok, note = "要確認", NOTE_UNKNOWN
        elif pays & KOMECA_VALUES:
            ok, note = "可", ""
        else:
            ok, note = "不可", NOTE_NG
        lat, lon = shop.get("shop_latitude"), shop.get("shop_longitude")
        try:
            lat, lon = f"{float(lat):.6f}", f"{float(lon):.6f}"
        except (TypeError, ValueError):
            lat = lon = ""
        name = norm(shop.get("name"))
        stores.append({
            "会社": COMPANY, "店舗名": f"{bname} {name}", "住所": addr[len(pref):].strip(),
            "電話番号": norm(shop.get("tel")), "都道府県": pref, "ブランド": bname,
            "緯度": lat, "経度": lon, "利用可否": ok, "備考": note,
        })
        by[(bname, ok)] += 1
        if n % 100 == 0:
            print(f"  {n}/{len(ids)}")

    stores.sort(key=lambda s: (PREFS.index(s["都道府県"]) if s["都道府県"] in PREFS else 99, s["ブランド"], s["住所"]))
    write_csv(PRIVATE_DIR / f"{COMPANY}.csv", stores, STORE_COLUMNS)
    with_xy = sum(1 for s in stores if s["緯度"])
    summary = ", ".join(f"{k[0]} {k[1]} {v}" for k, v in sorted(by.items()))
    print(f"件数: {len(stores)}(座標あり {with_xy})  {summary}")
    notes = PRIVATE_DIR / f"{COMPANY}_notes.txt"
    notes.parent.mkdir(parents=True, exist_ok=True)
    notes.write_text("\n".join([
        f"出典: コメダ公式 店舗検索 {SEARCH_URL} (画面が使う API {API}/v1/hp/shop)",
        f"取得日: {today}  対象: 国内全店(海外の店は除く)",
        f"件数: {len(stores)}(座標あり {with_xy})",
        "ブランド別: " + summary,
        "取れなかった店: " + (", ".join(missing) or "なし"),
        "住所の無い見本の店として入れなかったもの: " + (", ".join(skipped) or "なし"),
        f"優待の決まり: {BENEFIT_FAQ}",
        "・優待は電子マネー KOMECA へのチャージ。「KOMECA取扱店」の表示がある店で使える(一部店舗を除く)",
        "・対象ブランド: コメダ珈琲店、おかげ庵、KOMEDA is □、ADEMOK、大餡吉日、米屋の太郎、ジェリコ堂",
        "・店舗検索の支払方法に「コメカ」「モバイルコメカ」があれば「可」、無ければ「不可」、載っていなければ「要確認」",
        "緯度経度: 店舗検索の API の値",
        "公開: 不可(https://www.komeda.co.jp/guide/ が無断の使用・複製・転載を禁止)",
    ]) + "\n", encoding="utf-8")

    print(f"書き出し: {PRIVATE_DIR / (COMPANY + '.csv')}(コミットされません)")

if __name__ == "__main__":
    main()
