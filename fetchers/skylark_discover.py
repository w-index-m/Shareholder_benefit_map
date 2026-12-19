"""
fetchers/skylark_discover.py  (調べる用。店舗一覧の作り方が決まったら消す)
すかいらーく優待券の店舗検索(store-info.skylark.co.jp/yutaiken/)が、店舗の一覧をどこから
読んでいるかを調べる。HTML と、そこから読み込んでいる JS を取り、URL らしい文字列を書き出す。
アクセスは 1 件ずつ 2 秒あける。
"""
from __future__ import annotations

import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://store-info.skylark.co.jp"
PAGES = ["/yutaiken/map/198177/"]
UA = "ShareholderBenefitMap/7.0 (store list; 1 req per 2s)"
OUT = Path(__file__).resolve().parent / "_discover" / "skylark.txt"


def get(url: str) -> str:
    time.sleep(2)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8", "replace")
    except Exception as e:
        return f"!! {e}"


def main() -> None:
    out: list[str] = []
    scripts: list[str] = []
    for p in PAGES:
        body = get(BASE + p)
        out.append(f"===== PAGE {p} ({len(body)} chars)")
        out.append(body[:6000])
        out.append("----- tail")
        out.append(body[-3000:])
        for s in re.findall(r'<script[^>]+src="([^"]+)"', body):
            u = urllib.parse.urljoin(BASE + p, s)
            if u not in scripts:
                scripts.append(u)
        for m in re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>', body, re.S):
            if m.strip():
                out.append(f"----- inline script ({len(m)} chars)")
                out.append(m[:4000])
    out.append("===== SCRIPTS")
    out += scripts
    kws = ["/api/", "baseURL", "map_id", "/points", "bounds", "per_page", "page_size", "limit",
           "keyword", "category", "search_conditions"]
    for u in scripts:
        if "/static/bundle" not in u:
            continue
        js = get(u)
        out.append(f"===== JS {u} ({len(js)} chars)")
        for kw in kws:
            for i, m in enumerate(re.finditer(re.escape(kw), js)):
                if i >= 8:
                    break
                out.append(f"  [{kw}#{i}] " + js[max(0, m.start() - 300): m.start() + 400].replace("\n", " "))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(out), encoding="utf-8")
    print(f"wrote {OUT} ({len(out)} lines)")


if __name__ == "__main__":
    sys.exit(main())
