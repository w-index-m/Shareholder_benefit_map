#!/bin/bash
F=fetchers/fivec_fetch.py
python $F pages joyfull_probe https://www.joyfull.co.jp/sitemap.xml 'https://files.joyfull.co.jp/assets/build/script-front.js?v=ecf50e3' \
  'https://www.joyfull.co.jp/shop?area=9' 'https://www.joyfull.co.jp/shop?prefecture=40&keyword=' https://corporate.joyfull.co.jp/numbers
