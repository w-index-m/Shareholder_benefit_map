#!/bin/bash
# この作業ブランチでワークフローが実行する手順(push のたびに書き換える)。サイトごとに並行。
F=fetchers/fivec_fetch.py
python $F canly shoplist.teke-teke.com uc > out/uc.log 2>&1 &
( python $F pages joyfull_pages2 https://www.kitchenjiro.co.jp/map/index.html
  python $F joyfull ) > out/joyfull.log 2>&1 &
python $F geocode fetchers/fivec_geo_in.csv > out/geo.log 2>&1 &
wait
tail -n 60 out/*.log
