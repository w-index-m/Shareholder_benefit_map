"""公式の店舗検索ページを iframe で埋め込めるかを調べる(X-Frame-Options / CSP frame-ancestors / フレーム外し JS)。
あわせて、サイトの規約らしきページで「フレーム」「リンク」の書き方を短く拾う。ページの本文は保存しない。"""
import json, re, time, urllib.request, urllib.error, urllib.parse
LAT, LON = 35.6896, 139.7006
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
PAGES0 = {
 "松屋": ["https://pkg.navitime.co.jp/matsuyafoods/spot/list?address=13&search=address",
          "https://pkg.navitime.co.jp/matsuyafoods/spot/list/map?search=around&lat={lat}&lon={lon}"],
 "吉野家": ["https://stores.yoshinoya-holdings.com/yoshinoya-holdings/spot/list?address=13&search=address",
          "https://stores.yoshinoya-holdings.com/yoshinoya-holdings/spot/list/map?search=around&lat={lat}&lon={lon}"],
 "ドトール": ["https://shop.doutor.co.jp/doutor/spot/list?address=13&search=address",
          "https://shop.doutor.co.jp/doutor/spot/list/map?search=around&lat={lat}&lon={lon}"],
 "アークランズ": ["https://shop.arclandservice.co.jp/ae-shop/spot/list?address=13&search=address",
          "https://shop.arclandservice.co.jp/ae-shop/spot/list/map?search=around&lat={lat}&lon={lon}"],
 "ウエルシア": ["https://store.welcia.co.jp/welcia/spot/list?address=13&search=address",
          "https://store.welcia.co.jp/welcia/spot/list/map?search=around&lat={lat}&lon={lon}"],
 "イオン": ["https://www.aeon.com/store/list/?lat={lat}&lng={lon}"],
 "ミスタードーナツ": ["https://md.mapion.co.jp/b/misterdonut/attr/?t=attr_con&kencode=13"],
 "マクドナルド": ["https://map.mcdonalds.co.jp/"],
 "ゼンショー": ["https://maps.zensho.co.jp/jp/index_map.html"],
 "コロワイド": ["https://www.colowide.co.jp/gs/"],
 "ツルハ": ["https://shop.tsuruha-g.com/"],
 "モスバーガー": ["https://www.mos.jp/shop/"],
}
TOPS = {
 "松屋": ["https://www.matsuyafoods.co.jp/", "https://pkg.navitime.co.jp/matsuyafoods/"],
 "吉野家": ["https://www.yoshinoya.com/", "https://stores.yoshinoya-holdings.com/yoshinoya-holdings/"],
 "ドトール": ["https://www.doutor.co.jp/"],
 "アークランズ": ["https://www.arclands.co.jp/", "https://www.arclandservice.co.jp/"],
 "ウエルシア": ["https://www.welcia.co.jp/"],
 "イオン": ["https://www.aeon.com/", "https://www.aeon.info/"],
 "マクドナルド": ["https://www.mcdonalds.co.jp/"],
 "コロワイド": ["https://www.colowide.co.jp/"],
 "ツルハ": ["https://www.tsuruha.co.jp/", "https://www.tsuruha-hd.com/"],
 "モスバーガー": ["https://www.mos.jp/"],
 "NAVITIME(店舗検索の運営)": ["https://pkg.navitime.co.jp/matsuyafoods/spot/list?address=13&search=address"],
}
PAGES = TOPS
BUSTCTX = ["https://pkg.navitime.co.jp/matsuyafoods/spot/list/map?search=around&lat=35.6896&lon=139.7006"]
TERMS_HINT = re.compile(r"規約|ポリシー|免責|著作権|利用規約|サイトポリシー|サイトのご利用|ご利用にあたって|このサイトについて|当サイトについて|ご利用条件|リンクについて|サイト利用")
KEY = re.compile(r"フレーム|frame|リンク")
BUST = re.compile(r"top\.location|window\.top\s*!==?\s*window|self\s*!==?\s*top|parent\.location")

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ja"})
    with urllib.request.urlopen(req, timeout=25) as r:
        body = r.read(800000)
        cs = r.headers.get_content_charset() or "utf-8"
        return r.status, r.geturl(), dict(r.headers), body.decode(cs, "replace")

def strip(html):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S | re.I)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))

out = {}
for co, urls in PAGES.items():
    rows = []
    for u in urls:
        u = u.format(lat=LAT, lon=LON)
        rec = {"url": u}
        try:
            st, fin, h, body = get(u)
            hl = {k.lower(): v for k, v in h.items()}
            csp = hl.get("content-security-policy", "")
            fa = re.search(r"frame-ancestors[^;]*", csp)
            meta_csp = re.search(r'http-equiv=["\']?content-security-policy[^>]*content=["\']([^"\']*)', body, re.I)
            rec.update(status=st, final=fin, xfo=hl.get("x-frame-options", ""),
                       frame_ancestors=fa.group(0) if fa else "",
                       meta_frame_ancestors=(re.search(r"frame-ancestors[^;]*", meta_csp.group(1)).group(0)
                                             if meta_csp and "frame-ancestors" in meta_csp.group(1) else ""),
                       bust_js=sorted(set(m.group(0) for m in BUST.finditer(body)))[:4])
            # 規約らしきリンク
            links = []
            for m in re.finditer(r'<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', body, re.S | re.I):
                txt = strip(m.group(2)).strip()
                if TERMS_HINT.search(txt):
                    links.append((txt[:30], urllib.parse.urljoin(fin, m.group(1))))
            rec["terms_links"] = links[:6]
        except Exception as e:
            rec["error"] = repr(e)[:200]
        rows.append(rec)
        time.sleep(1)
    # 規約ページ(重複を除いて最大3つ)
    seen, terms = set(), []
    for r in rows:
        for txt, href in r.get("terms_links", []):
            if href in seen or len(terms) >= 4:
                continue
            seen.add(href)
            t = {"title": txt, "url": href}
            try:
                st, fin, h, body = get(href)
                text = strip(body)
                snips = []
                for m in KEY.finditer(text):
                    s = text[max(0, m.start() - 50): m.end() + 70]
                    if not any(s[:40] in x for x in snips):
                        snips.append(s)
                t.update(status=st, snippets=snips[:8])
            except Exception as e:
                t["error"] = repr(e)[:200]
            terms.append(t)
            time.sleep(1)
    out[co] = {"pages": rows, "terms": terms}
ctx = []
for u in BUSTCTX:
    try:
        st, fin, h, body = get(u)
        for m in BUST.finditer(body):
            ctx.append(body[max(0, m.start()-160): m.end()+120])
    except Exception as e:
        ctx.append(repr(e)[:200])
out["_bust_context"] = ctx[:6]
json.dump(out, open("probe.json", "w"), ensure_ascii=False, indent=1)
