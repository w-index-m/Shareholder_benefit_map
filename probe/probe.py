"""公式の店舗検索で、都道府県・市区町村・緯度経度の絞り込み URL が効くかを調べる。
ページの中身は保存しない(数と題名だけ)。"""
import json, re, time, urllib.request, urllib.error
LAT, LON = 35.6896, 139.7006   # 新宿駅
NAV = {
 "松屋": "https://pkg.navitime.co.jp/matsuyafoods",
 "吉野家": "https://stores.yoshinoya-holdings.com/yoshinoya-holdings",
 "ドトール": "https://shop.doutor.co.jp/doutor",
 "ウエルシア": "https://store.welcia.co.jp/welcia",
 "アークランズ": "https://pkg.navitime.co.jp/ae-shop",
}
nav_paths = [
 "/spot/list?address=13&search=address", "/address/list?address=13&search=address",
 "/spot/list?address=13104&search=address", "/address/list?address=13104&search=address",
 "/spot/list?search=around&lat={lat}&lon={lon}", "/around/list?lat={lat}&lon={lon}",
 "/spot/list/map?search=around&lat={lat}&lon={lon}", "/search/map?lat={lat}&lon={lon}",
 "/spot/list?lat={lat}&lon={lon}", "/map?lat={lat}&lon={lon}",
]
OTHER = {
 "イオン": ["https://www.aeon.com/store/list/?pref=13", "https://www.aeon.com/store/list/?prefecture=13",
           "https://www.aeon.com/store/list/tokyo/", "https://www.aeon.com/store/list/?lat={lat}&lng={lon}"],
 "マクドナルド": ["https://map.mcdonalds.co.jp/map/13", "https://map.mcdonalds.co.jp/map/13104",
           "https://map.mcdonalds.co.jp/search?lat={lat}&lng={lon}", "https://map.mcdonalds.co.jp/map?lat={lat}&lng={lon}",
           "https://map.mcdonalds.co.jp/?lat={lat}&lng={lon}"],
 "ゼンショー": ["https://maps.zensho.co.jp/jp/index_map.html?pref=13", "https://maps.zensho.co.jp/jp/?lat={lat}&lng={lon}",
           "https://maps.zensho.co.jp/jp/list/13/", "https://maps.zensho.co.jp/jp/index_list.html?pref=13"],
 "コロワイド": ["https://www.colowide.co.jp/gs/?pref=13", "https://www.colowide.co.jp/gs/search/?pref=13",
           "https://www.colowide.co.jp/gs/?prefecture=13", "https://www.colowide.co.jp/gs/?lat={lat}&lng={lon}"],
 "トリドール": ["https://stores.toridoll.com/?pref=13", "https://stores.toridoll.com/search?q=新宿",
           "https://stores.toridoll.com/?lat={lat}&lng={lon}"],
 "コメダ": ["https://www.komeda.co.jp/shop/?pref=13", "https://www.komeda.co.jp/search/shoplist.php?pref=13",
           "https://www.komeda.co.jp/shop/list.php?pref=13", "https://www.komeda.co.jp/shop/?lat={lat}&lng={lon}"],
 "ハニーズ": ["https://www.honeys.co.jp/shop?pref=13", "https://www.honeys.co.jp/shop?prefecture=13",
           "https://www.honeys.co.jp/shop/list?pref=13", "https://www.honeys.co.jp/shop?area=13"],
 "ビックカメラ": ["https://www.biccamera.com/bc/i/shop/shoplist/index.jsp?area=kanto",
           "https://www.biccamera.com/bc/i/shop/shoplist/index.jsp#kanto"],
 "ツルハ": ["https://shop.tsuruha-g.com/?pref=13", "https://shop.tsuruha-g.com/search?pref=13",
           "https://shop.tsuruha-g.com/spot/list?address=13&search=address",
           "https://shop.tsuruha-g.com/address/list?address=13&search=address"],
 "ミスタードーナツ": ["https://md.mapion.co.jp/b/misterdonut/attr/?t=attr_con&kencode=13",
           "https://md.mapion.co.jp/b/misterdonut/around/?lat={lat}&lon={lon}",
           "https://md.mapion.co.jp/b/misterdonut/search/?lat={lat}&lon={lon}"],
 "モス": ["https://www.mos.jp/shop/?pref=13", "https://www.mos.jp/shop/search/?pref=13",
           "https://www.mos.jp/shop/result/?lat={lat}&lng={lon}"],
 "ルノアール": ["https://www.ginza-renoir.co.jp/shopsearch/?pref=13", "https://www.ginza-renoir.co.jp/shopsearch/?pref=東京都",
           "https://www.ginza-renoir.co.jp/shopsearch/?area=tokyo"],
 "東和フード": ["https://www.towafood-net.co.jp/shop/store/?pref=13", "https://www.towafood-net.co.jp/shop/store/?pref=東京都",
           "https://www.towafood-net.co.jp/shop/store/?area=13"],
 "ユナイテッド&コレクティブ": ["https://shoplist.teke-teke.com/?pref=13", "https://shoplist.teke-teke.com/search?pref=13",
           "https://shoplist.teke-teke.com/?prefecture=東京都"],
 "ヨシックス": ["https://yossix-shop.com/?pref=13", "https://yossix-shop.com/pref/13", "https://yossix-shop.com/search?pref=13",
           "https://yossix-shop.com/?lat={lat}&lng={lon}"],
}
urls = []
YLAT, YLON = 35.4658, 139.6223  # 横浜駅
for k, b in {"松屋": "https://pkg.navitime.co.jp/matsuyafoods", "ドトール": "https://shop.doutor.co.jp/doutor"}.items():
    for q in ["/spot/list?address=14&search=address", "/spot/list?address=14103&search=address",
              "/spot/list?address=14100&search=address", "/spot/list?address=14130&search=address"]:
        urls.append((k, q, b + q))
    urls.append((k, "map", b + "/spot/list/map?search=around&lat=%s&lon=%s" % (YLAT, YLON)))
urls += [("ミスド", "", "https://md.mapion.co.jp/b/misterdonut/attr/?t=attr_con&kencode=14"),
         ("イオン", "", "https://www.aeon.com/store/list/?lat=%s&lng=%s" % (YLAT, YLON)),
         ("モス", "", "https://www.mos.jp/shop/search/?pref=14")]
out = []
for k, tmpl, u in urls:
    url = u.format(lat=LAT, lon=LON)
    rec = {"会社": k, "url": url}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; link-check)"})
        with urllib.request.urlopen(req, timeout=25) as r:
            body = r.read(3_000_000).decode("utf-8", "replace")
            rec.update(status=r.status, final=r.geturl())
    except urllib.error.HTTPError as e:
        rec.update(status=e.code); body = ""
    except Exception as e:
        rec.update(status=0, err=type(e).__name__); body = ""
    t = re.search(r"<title>(.*?)</title>", body, re.S)
    rec.update(len=len(body), title=(t.group(1).strip()[:80] if t else ""),
               **{w: body.count(w) for w in ["東京都", "神奈川県", "北海道", "新宿", "横浜", "西区", "川崎", "35.4658", "139.6223", "大阪"]})
    out.append(rec); print(json.dumps(rec, ensure_ascii=False))
    time.sleep(1.5)
json.dump(out, open("probe.json", "w"), ensure_ascii=False, indent=1)
