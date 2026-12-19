"""
fetchers/fivec_recon.py
5 社(ユナイテッド&コレクティブ・ジョイフル・大庄・WDI・ヨシックス)の下調べ。
robots.txt と、優待・店舗検索・規約のページをそのまま保存する(2 秒あける)。
使い方: python fetchers/fivec_recon.py urls.txt   (1 行 1 URL)
結果は out/recon/ に置く(ワークフローが暗号化して持ち出す)。
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

UA = "ShareholderBenefitMap/7.0 (+https://github.com/w-index-m/shareholder_benefit_map)"
OUT = Path("out/recon")
OUT.mkdir(parents=True, exist_ok=True)


def get(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ja"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, r.geturl(), r.headers.get("Content-Type", ""), r.read()
    except urllib.error.HTTPError as e:
        return e.code, url, e.headers.get("Content-Type", "") if e.headers else "", e.read() or b""
    except Exception as e:
        return 0, url, "", str(e).encode()


def main():
    urls = [u.strip() for u in Path(sys.argv[1]).read_text().splitlines()
            if u.strip() and not u.startswith("#")]
    hosts = sorted({urllib.parse.urlsplit(u).netloc for u in urls})
    urls = [f"https://{h}/robots.txt" for h in hosts] + urls
    index = []
    for u in urls:
        st, final, ct, body = get(u)
        name = re.sub(r"[^A-Za-z0-9._-]+", "_", u.split("://", 1)[1])[:120]
        name += "_" + hashlib.md5(u.encode()).hexdigest()[:6]
        (OUT / name).write_bytes(body)
        index.append({"url": u, "status": st, "final": final, "type": ct, "bytes": len(body), "file": name})
        print(st, len(body), u)
        time.sleep(2)
    (OUT / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
