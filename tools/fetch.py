# 吉野家HD グループ店舗検索(NAVITIME)の店舗データを集める。
# 店舗の中身は公開ログに出さない(件数と項目名だけ)。中身は shops.json に書き、ワークフローが暗号化する。
import json, time, urllib.request, urllib.parse, collections, sys
UA = "ShareholderBenefitMap/7.0 (store list; 1 req per 2s)"
API = "https://stores.yoshinoya-holdings.com/yoshinoya-holdings/api/proxy2/shop/list"
REF = "https://stores.yoshinoya-holdings.com/yoshinoya-holdings/spot/list?c_d1=1"
def get(params):
    time.sleep(2)
    u = API + "?" + urllib.parse.urlencode(params)
    for a in range(3):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Referer": REF, "Accept": "application/json"}), timeout=60)
            return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            print("HTTP", e.code, sorted(params), file=sys.stderr); time.sleep(5)
        except Exception as e:
            print("ERR", type(e).__name__, file=sys.stderr); time.sleep(5)
    return None
base = {"datum": "wgs84", "add": "detail", "business-hours": "all"}
j = get(dict(base, limit=1)); print("total(all)", j and j.get("count"))
j = get(dict(base, limit=1, d1="true")); print("total(d1)", j and j.get("count"))
shops = {}
LIMIT = 100
for pc in range(1, 48):
    off = 0
    while True:
        j = get(dict(base, address=f"{pc:02d}", limit=LIMIT, offset=off))
        if not j: print("fail", pc, off); break
        items = j.get("items", [])
        new = 0
        for it in items:
            if it.get("code") not in shops: new += 1
            shops[it.get("code")] = it
        tot = (j.get("count") or {}).get("total")
        off += len(items)
        if not items or new == 0 or (tot is not None and off >= tot): break
    print("pref", pc, "total", tot, "collected", len(shops))
json.dump(list(shops.values()), open("shops.json", "w"), ensure_ascii=False)
# 形だけ表示
it0 = next(iter(shops.values()))
print("keys", sorted(it0.keys()))
for k, v in it0.items():
    if isinstance(v, (list, dict)): print(" ", k, type(v).__name__, json.dumps(v, ensure_ascii=False)[:0] or "")
cat = collections.Counter(); det = collections.Counter(); det_keys = set()
for it in shops.values():
    for c in it.get("categories", []) or []: cat[(c.get("code"), c.get("name"))] += 1
    for d in it.get("details", []) or []:
        det[(d.get("code"), d.get("name"))] += 1; det_keys |= set(d.keys())
print("categories", cat.most_common(60)); print("details", det.most_common(60)); print("detail-keys", det_keys)
print("item-subkeys", {k: (sorted(v[0].keys()) if isinstance(v, list) and v and isinstance(v[0], dict) else sorted(v.keys()) if isinstance(v, dict) else type(v).__name__) for k, v in it0.items()})
