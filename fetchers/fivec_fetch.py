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
    for c in codes:
        html = get(f"https://www.joyfull.co.jp/shop?prefecture={c}").decode("utf-8", "ignore")
        n = 0
        for m in re.finditer(r'<a href="https://www\.joyfull\.co\.jp/shop/(\d+)"[^>]*class="result-shop-item"([^>]*)>', html):
            attrs = dict(re.findall(r'(data-[a-z-]+)="([^"]*)"', m.group(2)))
            attrs["id"] = m.group(1)
            attrs["pref_code"] = c
            items[m.group(1)] = attrs
            n += 1
        cnt = re.search(r"(\d+)\s*</[^>]+>\s*<[^>]+>\s*件の店舗", html)
        print(f"  pref {c}: {n} 件 (表示 {cnt.group(1) if cnt else '?'})", flush=True)
    print(f"ジョイフル 一覧 {len(items)}", flush=True)
    out.mkdir(parents=True, exist_ok=True)
    (out / "list.json").write_text(json.dumps(list(items.values()), ensure_ascii=False))
    for i, sid in enumerate(sorted(items, key=int), 1):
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


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "canly":
        canly(*args)
    elif cmd == "pages":
        pages(args[0], args[1:])
    else:
        globals()[cmd]()
