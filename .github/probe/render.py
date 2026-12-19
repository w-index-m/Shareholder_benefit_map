# 一時: JS で表示する店舗ページを描画して本文とリンクを保存する
import json, sys, time, re
from playwright.sync_api import sync_playwright
urls = json.load(open(sys.argv[1]))
out = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(locale="ja-JP", extra_http_headers={"Accept-Language":"ja"}, user_agent="ShareholderBenefitMap/7.0 (+https://github.com/w-index-m/shareholder_benefit_map)")
    for name, u in urls.items():
        time.sleep(2)
        try:
            pg.goto(u, wait_until="load", timeout=90000)
            for _ in range(8):
                pg.mouse.wheel(0, 4000); time.sleep(0.7)
            pg.wait_for_timeout(4000)
            links = pg.eval_on_selector_all("a[href]", "els => els.map(e => [e.href, e.innerText.trim().slice(0,80)])")
            out[name] = dict(url=u, final=pg.url, text=pg.inner_text("body"), links=links)
            open(f"r_{name}.html", "w").write(pg.content())
            print(name, "ok", len(out[name]["text"]), len(links))
        except Exception as e:
            out[name] = dict(url=u, error=str(e)); print(name, "ERR", e)
    b.close()
json.dump(out, open("rendered.json", "w"), ensure_ascii=False)
