"""
scripts/build_stations.py
内蔵の駅の一覧(data/stations.csv)の緯度経度を、OpenStreetMap(Nominatim)の駅の位置で確かめて直す。
- 駅(railway=station / halt)として見つかったものだけを使う。見つからなければ元の値のまま。
- 元の値とのずれ(m)を「内蔵の値とのずれm」に書く。
- Nominatim の決まりに従い 1 秒 1 件。User-Agent に個人の情報は入れない。
使い方: python scripts/build_stations.py
"""
from __future__ import annotations

import csv
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from area_coords import pick_osm_station  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "data" / "stations.csv"
UA = "ShareholderBenefitMap/7.0 (station coordinates check; batch, 1 req/s)"
COLS = ["駅", "緯度", "経度", "出典", "内蔵の値とのずれm"]
# 首都圏(関東)の範囲。同じ名前の駅がほかの地方にあっても選ばない
BOX = (34.8, 138.8, 36.5, 140.9)


def dist_m(a, b):
    R = 6371000.0
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def osm_station(name: str, near):
    in_box = BOX[0] <= near[0] <= BOX[2] and BOX[1] <= near[1] <= BOX[3]
    q = {"q": f"{name}駅", "format": "jsonv2", "limit": 20, "countrycodes": "jp", "accept-language": "ja"}
    if in_box:  # 関東の駅は関東の中だけで探す(同じ名前のほかの地方の駅を選ばない)
        q.update(viewbox=f"{BOX[1]},{BOX[2]},{BOX[3]},{BOX[0]}", bounded=1)
    req = urllib.request.Request("https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(q),
                                 headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read())
    p = pick_osm_station(data, name, near)
    # 元の値から 30km 以上離れたものは、別の同じ名前の駅とみなして使わない
    return p if p and dist_m(p, near) < 30000 else None


def main() -> int:
    rows = list(csv.DictReader(open(CSV, encoding="utf-8")))
    changed = 0
    for r in rows:
        orig = (float(r["緯度"]), float(r["経度"]))
        try:
            p = osm_station(r["駅"], orig)
        except Exception as e:  # 通信の失敗は元の値のまま
            print(f"  ! {r['駅']}: {e}", file=sys.stderr)
            p = None
        time.sleep(1.1)
        if p:
            d = round(dist_m(orig, p))
            if r["出典"] != "OpenStreetMap":
                r["内蔵の値とのずれm"] = str(d)
            r["緯度"], r["経度"], r["出典"] = f"{p[0]:.6f}", f"{p[1]:.6f}", "OpenStreetMap"
            changed += 1
            print(f"{r['駅']}: {d} m")
        else:
            print(f"{r['駅']}: 見つからず(元の値のまま)")
    w = csv.DictWriter(open(CSV, "w", encoding="utf-8", newline=""), fieldnames=COLS)
    w.writeheader()
    w.writerows(rows)
    print(f"OpenStreetMap で確かめた駅: {changed}/{len(rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
