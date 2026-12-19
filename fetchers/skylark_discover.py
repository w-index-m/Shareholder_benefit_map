"""
fetchers/skylark_discover.py  (調べる用。店舗一覧の作り方が決まったら消す)
すかいらーく優待券の店舗検索(store-info.skylark.co.jp/yutaiken/)の API の呼び方を調べる。
アクセスは 1 件ずつ 2 秒あける。
"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from pathlib import Path

BASE = "https://store-info.skylark.co.jp"
UA = "ShareholderBenefitMap/7.0 (store list; 1 req per 2s)"
OUT = Path(__file__).resolve().parent / "_discover" / "skylark.txt"


def get(url: str) -> tuple[int, str]:
    time.sleep(2)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Content-Type": "application/json",
                                               "Referer": BASE + "/yutaiken/"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:500]
    except Exception as e:
        return 0, f"!! {e}"


def main() -> None:
    out: list[str] = []
    st, page = get(BASE + "/yutaiken/")
    m = re.search(r"const storelocator = (\{.*?\});\s*\n", page, re.S)
    if m:
        cfg = json.loads(m.group(1))
        out.append("===== CONFIG KEYS: " + ", ".join(cfg.keys()))
        for k, v in cfg.items():
            if k in ("colors", "search_conditions"):
                continue
            out.append(f"  {k} = {json.dumps(v, ensure_ascii=False)[:1500]}")
        for sc in cfg.get("search_conditions", []):
            out.append(f"  search_condition {sc.get('id')}: " + json.dumps(
                [(d.get("name"), d.get("conditions")) for d in sc.get("data", [])], ensure_ascii=False)[:3000])
    bundle = re.search(r'src="(/static/bundle-[^"]+\.js)"', page)
    if bundle:
        st, js = get(BASE + bundle.group(1))
        for kw in ["u=null!=t.bounds", "fetch_points(", "is_yutaiken", "isYutaiken", "backend_filters:"]:
            for i, mm in enumerate(re.finditer(re.escape(kw), js)):
                if i >= 4:
                    break
                out.append(f"  [{kw}#{i}] " + js[max(0, mm.start() - 200): mm.start() + 1500])
    for path in ["/api/point/", "/yutaiken/api/point/", "/api/point/198177/", "/yutaiken/api/point/198177/",
                 "/api/point/?text=" + urllib.request.quote("横浜"),
                 "/yutaiken/api/point/?text=" + urllib.request.quote("横浜")]:
        st, body = get(BASE + path)
        out.append(f"===== API {path} -> {st} ({len(body)} chars)")
        out.append(body[:2500])
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(out), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
