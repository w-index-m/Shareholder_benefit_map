import re, time, urllib.request
UA = "ShareholderBenefitMap/7.0 (store list; 1 req per 2s)"
BASE = "https://stores.yoshinoya-holdings.com"
def get(u):
    time.sleep(2)
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=40)
        return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
s, t = get(BASE + "/robots.txt")
print("ROBOTS-FULL"); print("\n".join(l for l in t.splitlines() if "yoshinoya" in l or "Disallow" in l or "User-agent" in l or "Sitemap" in l))
s, html = get(BASE + "/yoshinoya-holdings/spot/list?c_d1=1")
for kw in ["signatureMatch", "function getJsonData", "proxy2/shop/list", "shop/count/address", "c_d1", "beforeSend", "X-", "signature"]:
    for m in list(re.finditer(re.escape(kw), html))[:3]:
        print(f"===== {kw} @{m.start()}"); print(html[max(0,m.start()-1200):m.start()+1500])
