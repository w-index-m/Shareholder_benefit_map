# 公開ログに店舗の中身を出さない。サイトのコードの API の場所と JSON の形だけを出す。
import re, sys, json, time, urllib.request, urllib.parse
UA = "ShareholderBenefitMap/7.0 (store list; 1 req per 2s)"
BASE = "https://stores.yoshinoya-holdings.com"
def get(u):
    time.sleep(2)
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=40)
        return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return 0, str(e)
s, t = get(BASE + "/robots.txt"); print("robots", s); print(t[:800])
s, html = get(BASE + "/yoshinoya-holdings/spot/list?c_d1=1"); print("list", s, len(html))
scripts = set(re.findall(r'src="([^"]+\.js[^"]*)"', html))
print("scripts", scripts)
for m in sorted(set(re.findall(r'["\'](/[^"\']*api[^"\']*)["\']', html)))[:40]: print("html-api", m)
for m in sorted(set(re.findall(r'(c_d\d+|c_[a-z0-9_]+)', html)))[:60]: print("param", m)
for line in re.findall(r'.{0,120}(?:apiUrl|api_url|proxy|endpoint|/api/).{0,160}', html)[:20]: print("ctx", line)
for sc in scripts:
    u = urllib.parse.urljoin(BASE + "/yoshinoya-holdings/spot/list", sc)
    s, js = get(u); print("js", s, u, len(js))
    for m in sorted(set(re.findall(r'["\'`](/?[^"\'`\s]*(?:api|proxy)[^"\'`\s]*)["\'`]', js)))[:60]: print("  js-api", m)
s, d = get(BASE + "/yoshinoya-holdings/spot/detail?code=0000006438"); print("detail", s, len(d))
for line in re.findall(r'.{0,80}(?:lat|lon|緯度|経度|coord).{0,80}', d)[:10]: print("dctx", line)
