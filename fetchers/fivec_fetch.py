"""
fetchers/fivec_fetch.py
5 社の店舗検索から、店舗の元データ(HTML / JSON)を集めて out/<会社>/ に置く(作業用)。
CSV への変換は手元で行う。アクセスは 1 件ごとに 2 秒あける。robots.txt はどのサイトも取得を許可。

    python fetchers/fivec_fetch.py canly yossix-shop.com yossix
    python fetchers/fivec_fetch.py canly shoplist.teke-teke.com uc
    python fetchers/fivec_fetch.py joyfull
    python fetchers/fivec_fetch.py daisyo
    python fetchers/fivec_fetch.py wdi
    python fetchers/fivec_fetch.py pages <dir> <url>...
"""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

PREFS = ("北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県 茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県 "
         "新潟県 富山県 石川県 福井県 山梨県 長野県 岐阜県 静岡県 愛知県 三重県 滋賀県 京都府 大阪府 兵庫県 "
         "奈良県 和歌山県 鳥取県 島根県 岡山県 広島県 山口県 徳島県 香川県 愛媛県 高知県 福岡県 佐賀県 長崎県 "
         "熊本県 大分県 宮崎県 鹿児島県 沖縄県").split()
UA = "ShareholderBenefitMap/7.0 (+https://github.com/w-index-m/shareholder_benefit_map)"
INTERVAL = 2.0
_last = 0.0


def get(url: str, data: bytes | None = None) -> bytes:
    global _last
    d = time.monotonic() - _last
    if d < INTERVAL:
        time.sleep(INTERVAL - d)
    _last = time.monotonic()
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept-Language": "ja"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            print(f"  HTTP {e.code} {url}", flush=True)
            if e.code in (403, 404, 410):
                return b""
        except Exception as e:
            print(f"  ERR {e} {url}", flush=True)
        time.sleep(5 * (attempt + 1))
    return b""


def save(path: Path, body: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(body))


def fname(url: str) -> str:
    return hashlib.md5(url.encode()).hexdigest()[:12] + ".gz"


# ---------- can-ly(ヨシックス・てけてけ の店舗検索。Next.js の __NEXT_DATA__ に店舗が入っている) ----------
def next_data(html: str):
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    return json.loads(m.group(1)) if m else None


def find_key(o, key):
    if isinstance(o, dict):
        if key in o:
            yield o[key]
        for v in o.values():
            yield from find_key(v, key)
    elif isinstance(o, list):
        for v in o:
            yield from find_key(v, key)


def shops_of(html: str):
    nd = next_data(html)
    if not nd:
        return [], None
    shops, total = [], None
    for v in find_key(nd, "shops"):
        if isinstance(v, list) and v and isinstance(v[0], dict) and "nameKanji" in v[0]:
            shops = v
            break
    for v in find_key(nd, "shopsData"):
        if isinstance(v, dict) and "totalCount" in v:
            total = v["totalCount"]
            break
    return shops, total


def canly(host: str, co: str):
    out = Path("out") / co
    base = f"https://{host}"
    top = get(base + "/").decode("utf-8", "ignore")
    prefs = sorted(set(re.findall(r'href="(/%[0-9A-F%]+/)"', top)))
    if not prefs:  # 都道府県へのリンクが無いサイトは 47 都道府県を順に試す
        prefs = ["/" + urllib.parse.quote(n) + "/" for n in PREFS]
    print(f"{host}: 都道府県 {len(prefs)}", flush=True)
    allshops, problems = {}, []
    for p in prefs:
        html = get(base + p).decode("utf-8", "ignore")
        shops, total = shops_of(html)
        for s in shops:
            allshops[s["id"]] = s
        print(f"  {urllib.parse.unquote(p)} {len(shops)}/{total}", flush=True)
        if total is not None and len(shops) < total:
            cities = sorted(set(re.findall(r'href="(%s%%[0-9A-F%%]+/)"' % re.escape(p), html)))
            got = {s["id"] for s in shops}
            for c in cities:
                ch = get(base + c).decode("utf-8", "ignore")
                cs, ct = shops_of(ch)
                for s in cs:
                    allshops[s["id"]] = s
                    got.add(s["id"])
                if ct is not None and len(cs) < ct:
                    problems.append(f"{urllib.parse.unquote(c)} {len(cs)}/{ct}")
            if len(got) < total:
                problems.append(f"{urllib.parse.unquote(p)} 市区町村をまとめても {len(got)}/{total}")
    out.mkdir(parents=True, exist_ok=True)
    (out / "shops.json").write_text(json.dumps(list(allshops.values()), ensure_ascii=False))
    (out / "problems.txt").write_text("\n".join(problems))
    print(f"{host}: 店舗 {len(allshops)}  問題 {problems}", flush=True)


# ---------- ジョイフル(都道府県の一覧に名前・住所・緯度経度、詳細ページに電話) ----------
def joyfull():
    out = Path("out/joyfull")
    top = get("https://www.joyfull.co.jp/shop").decode("utf-8", "ignore")
    codes = sorted({int(c) for c in re.findall(r"shop\?prefecture=(\d+)", top)})
    items = {}
    pat = r'<a href="https://www\.joyfull\.co\.jp/shop/(\d+)"[^>]*class="result-shop-item[^"]*"([^>]*)>'
    for c in codes:
        n, pg = 0, 1
        while pg <= 30:
            url = f"https://www.joyfull.co.jp/shop?prefecture={c}&keyword=" + (f"&page={pg}" if pg > 1 else "")
            body = get(url)
            save(out / "list" / f"{c:02d}_{pg}.html.gz", body)
            html = body.decode("utf-8", "ignore")
            new = 0
            for m in re.finditer(pat, html):
                if m.group(1) not in items:
                    new += 1
                attrs = dict(re.findall(r'(data-[a-z-]+)="([^"]*)"', m.group(2)))
                attrs["id"] = m.group(1)
                attrs["pref_code"] = c
                items[m.group(1)] = attrs
            n += new
            break  # keyword= を付けると 1 ページで全件出る
            pg += 1
        print(f"  pref {c}: {n} 件 ({pg} ページ)", flush=True)
    print(f"ジョイフル 一覧 {len(items)}", flush=True)
    out.mkdir(parents=True, exist_ok=True)
    (out / "list.json").write_text(json.dumps(list(items.values()), ensure_ascii=False))
    done = set(Path("fetchers/fivec_joyfull_done.txt").read_text().split()) if Path("fetchers/fivec_joyfull_done.txt").exists() else set()
    for i, sid in enumerate(sorted(set(items) - done, key=int), 1):
        save(out / "detail" / f"{sid}.html.gz", get(f"https://www.joyfull.co.jp/shop/{sid}"))
        if i % 100 == 0:
            print(f"  詳細 {i}/{len(items)}", flush=True)


# ---------- 大庄(都道府県ごとの検索結果、詳細ページに住所) ----------
def daisyo():
    out = Path("out/daisyo")
    shops = {}
    for p in range(1, 48):
        pg = 1
        while True:
            url = f"https://search.daisyo.co.jp/search.php?p={p}" + (f"&pg={pg}" if pg > 1 else "&b=&w=")
            body = get(url)
            save(out / "list" / f"{p:02d}_{pg}.html.gz", body)
            html = body.decode("euc-jp", "ignore")
            cds = re.findall(r'<a href="shop\.php\?shop_cd=(\d+)"><strong>', html)
            for cd in cds:
                shops.setdefault(cd, p)
            if f"search.php?p={p}&pg={pg + 1}" not in html or not cds:
                break
            pg += 1
        print(f"  pref {p}: 累計 {len(shops)}", flush=True)
    (out / "shops.json").write_text(json.dumps(shops))
    for i, cd in enumerate(sorted(shops), 1):
        save(out / "detail" / f"{cd}.html.gz", get(f"https://search.daisyo.co.jp/shop.php?shop_cd={cd}"))
        if i % 100 == 0:
            print(f"  詳細 {i}/{len(shops)}", flush=True)


# ---------- WDI(店舗検索の admin-ajax が JSON を返す) ----------
def wdi():
    out = Path("out/wdi")
    out.mkdir(parents=True, exist_ok=True)
    page = get("https://www.wdi.co.jp/restaurants-search").decode("utf-8", "ignore")
    (out / "search.html").write_text(page)
    ajax = "https://www.wdi.co.jp/wpdir/wp-admin/admin-ajax.php"

    def post(fields):
        data = urllib.parse.urlencode(fields + [("action", "rs_ajax_get_posts")]).encode()
        return get(ajax, data)

    (out / "all.json").write_bytes(post([]))
    (out / "yutai.json").write_bytes(post([("rs_situation_value[]", "71")]))
    brands = re.findall(r'name="rs_brand_check\[\]" value="(\d+)"', page)
    for b in brands:
        (out / f"brand_{b}.json").write_bytes(post([("rs_brand_value[]", b)]))
    areas = re.findall(r'name="rs_area_check\[\]" value="(\d+)"', page)
    for a in areas:
        (out / f"area_{a}.json").write_bytes(post([("rs_area_value[]", a)]))
    print(f"WDI ブランド {len(brands)} 地域 {len(areas)}", flush=True)


def pages(d: str, urls: list[str]):
    out = Path("out") / d
    idx = {}
    for u in urls:
        body = get(u)
        save(out / fname(u), body)
        idx[u] = fname(u)
        print(f"  {len(body)} {u}", flush=True)
    (out / "index.json").write_text(json.dumps(idx, ensure_ascii=False, indent=1))


def geocode(inp: str):
    """fivec_geo_in.csv(キー,都道府県,住所)の緯度経度を scripts/geocode.py で引く。"""
    import csv
    sys.path.insert(0, "scripts")
    sys.path.insert(0, ".")
    from geocode import Geocoder
    g = Geocoder()
    rows = list(csv.DictReader(open(inp, encoding="utf-8")))
    out = Path("out/geo")
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "geo_out.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["キー", "緯度", "経度"])
        for i, r in enumerate(rows, 1):
            lat, lon = g.lookup(r["都道府県"], r["住所"])
            w.writerow([r["キー"], lat, lon])
            if i % 50 == 0:
                print(f"  緯度経度 {i}/{len(rows)}", flush=True)
                f.flush()


def extras(co: str, *urls: str):
    """小さなブランドのページ(Wix など)から店名・住所・電話を読み、緯度経度まで付けて out/extras_<co>.json に置く。"""
    from bs4 import BeautifulSoup
    sys.path.insert(0, "scripts")
    sys.path.insert(0, ".")
    from geocode import Geocoder
    g = Geocoder()
    tel_re = re.compile(r"0\d{1,4}-\d{1,4}-\d{3,4}")
    res = []
    for u in urls:
        html = get(u).decode("utf-8", "ignore")
        soup = BeautifulSoup(html, "html.parser")
        title = (soup.title.string or "").split("|")[0].strip() if soup.title else ""
        lines = [x.strip() for x in soup.get_text("\n").split("\n") if x.strip()]
        for i, ln in enumerate(lines):
            ln2 = ln.lstrip("〒0123456789- ")
            pref = next((p for p in PREFS if ln2.startswith(p)), "")
            if not pref or len(ln2) < len(pref) + 4:
                continue
            near = lines[max(0, i - 8): i + 8]
            tel = next((m.group(0) for x in lines[i + 1: i + 8] for m in [tel_re.search(x)] if m), "") or \
                next((m.group(0) for x in reversed(lines[max(0, i - 8): i]) for m in [tel_re.search(x)] if m), "")
            name = next((x for x in reversed(lines[max(0, i - 8): i]) if re.search(r"店$|新太郎$|てけ八$", x)), title)
            lat, lon = g.lookup(pref, ln2[len(pref):].strip())
            res.append({"url": u, "name": name, "pref": pref, "addr": ln2, "tel": tel, "lat": lat, "lon": lon,
                        "context": near})
            print(f"  {name} / {ln2} / {tel} / {lat},{lon}", flush=True)
    Path("out").mkdir(exist_ok=True)
    Path(f"out/extras_{co}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "canly":
        canly(*args)
    elif cmd == "extras":
        extras(*args)
    elif cmd == "geocode":
        geocode(args[0])
    elif cmd == "pages":
        pages(args[0], args[1:])
    else:
        globals()[cmd]()
