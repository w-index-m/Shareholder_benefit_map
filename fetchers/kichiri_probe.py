"""一時: きちりの優待対象店舗 PDF を pdfs/ に保存する(読み取りの作り込み用、PR 前に消す)。"""
import urllib.request
from pathlib import Path

UA = "ShareholderBenefitMap/7.0 (+https://github.com/w-index-m/shareholder_benefit_map)"
URL = "https://www.kichiri.co.jp/ir/pdf/shopyutai.pdf"
req = urllib.request.Request(URL, headers={"User-Agent": UA})
data = urllib.request.urlopen(req, timeout=60).read()
out = Path(__file__).resolve().parent.parent / "pdfs" / "kichiri_probe.pdf"
out.write_bytes(data)
print(f"saved {len(data)} bytes")
