"""規約の「リンク」「フレーム」の部分を短く拾う(本文は保存しない)。"""
import json, re, time, urllib.request
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
URLS = {
 "松屋": ["https://www.matsuyafoods-holdings.co.jp/sitepolicy/"],
 "吉野家": ["https://www.yoshinoya.com/policy/", "https://www.yoshinoya.com/policy/site/", "https://www.yoshinoya-holdings.com/sitepolicy/", "https://www.yoshinoya-holdings.com/policy/"],
 "イオン": ["https://www.aeon.com/terms/", "https://www.aeon.com/policy/", "https://www.aeon.com/sitepolicy/", "https://www.aeon.com/news/20220426", "https://www.aeon.info/sitepolicy/", "https://www.aeon.info/terms/"],
 "モスバーガー": ["https://www.mos.jp/sitepolicy/", "https://www.mos.jp/policy/", "https://www.mos.jp/terms/", "https://www.mos.co.jp/sitepolicy/"],
 "NAVITIME": ["https://pkg.navitime.co.jp/terms", "https://www.navitime.co.jp/terms/", "https://corporate.navitime.co.jp/policy/", "https://www.navitime.co.jp/policy/"],
 "マクドナルド(地図)": ["https://map.mcdonalds.co.jp/"],
 "ゼンショー": ["https://www.zensho.co.jp/jp/terms/"],
}
KEY = re.compile(r"フレーム|frame|iframe|リンクについて|リンクする|リンクを|リンクは|ディープリンク")
def get(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept-Language": "ja"}), timeout=25)
    b = r.read(800000); return r.status, r.geturl(), {k.lower(): v for k, v in r.headers.items()}, b.decode(r.headers.get_content_charset() or "utf-8", "replace")
def strip(h):
    h = re.sub(r"<script.*?</script>|<style.*?</style>", " ", h, flags=re.S | re.I)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))
out = {}
for co, us in URLS.items():
    rows = []
    for u in us:
        rec = {"url": u}
        try:
            st, fin, h, body = get(u)
            t = strip(body); sn = []
            for m in KEY.finditer(t):
                s = t[max(0, m.start() - 30): m.end() + 220]
                if not any(s[:60] in x for x in sn): sn.append(s)
            rec.update(status=st, final=fin, xfo=h.get("x-frame-options", ""), csp_fa=(re.search(r"frame-ancestors[^;]*", h.get("content-security-policy", "")) or [""])[0], snippets=sn[:6])
        except Exception as e:
            rec["error"] = repr(e)[:150]
        rows.append(rec); time.sleep(1)
    out[co] = rows
json.dump(out, open("probe.json", "w"), ensure_ascii=False, indent=1)
