"""一時的: しまむら公式サイトから店舗検索・優待・規約のページを取る(Actions 用)。
使い方: python3 shimamura_fetch.py <出力フォルダ> probe|lists|details
robots.txt に従い、1.2 秒おきに取る。"""
import re, sys, time, urllib.request, urllib.robotparser, urllib.parse
from pathlib import Path
BASE = "https://www.shimamura.gr.jp"
UA = "Mozilla/5.0 (compatible; shareholder-benefit-map/1.0; +https://github.com/w-index-m/shareholder_benefit_map)"
out = Path(sys.argv[1]); mode = sys.argv[2]; out.mkdir(parents=True, exist_ok=True)
rp = urllib.robotparser.RobotFileParser()
def get(url, name=None, wait=1.2):
    if not rp.can_fetch(UA, url):
        print("robots disallow", url); return None
    time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ja"})
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                b = r.read()
            break
        except Exception as e:
            print("ERR", url, e); time.sleep(5)
    else:
        return None
    if name:
        (out / name).write_bytes(b)
    return b.decode("utf-8", "replace")
def fname(url):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", url.replace(BASE, ""))[:150] or "top"
# robots
rb = urllib.request.urlopen(urllib.request.Request(BASE + "/robots.txt", headers={"User-Agent": UA}), timeout=30).read().decode("utf-8", "replace")
(out / "robots.txt").write_text(rb); rp.parse(rb.splitlines()); print(rb[:2000])
if mode == "probe":
    seen = set()
    for u in ["/", "/ir/", "/ir/stock/", "/ir/stock/information.html", "/policy/", "/sitepolicy/", "/site/", "/terms/",
              "/shop/", "/shop/?q=1&step=1", "/shop/list/?p=13", "/shop/list/?q=1&p=13&step=2",
              "/shop/map_detail_2544.html", "/shop/map_detail_4751.html", "/sitemap.xml"]:
        t = get(BASE + u, fname(u) + ".html")
        seen.add(u)
        if not t: continue
        # 優待・規約らしいリンクと JS をたどる
        for href in re.findall(r'(?:href|src)="([^"#]+)"', t):
            full = urllib.parse.urljoin(BASE + u, href)
            if not full.startswith(BASE): continue
            p = full[len(BASE):]
            if p in seen: continue
            if re.search(r"(yutai|benefit|policy|terms|kiyaku|copyright|site|riyou|\.js|ir/stock|ir/library)", p, re.I) and not re.search(r"\.(png|jpe?g|gif|svg|pdf)$", p):
                seen.add(p); get(full, "link_" + fname(p))
    print("files", len(list(out.iterdir())))
