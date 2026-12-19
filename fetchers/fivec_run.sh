#!/bin/bash
# この作業ブランチでワークフローが実行する手順。ログには件数だけを出す(中身は暗号化した結果にだけ入る)。
F=fetchers/fivec_fetch.py
pip install -q beautifulsoup4
python $F joyfull > out/joyfull.log 2>&1 &
( python $F extras joyfull https://www.joyfull.co.jp/kirakuya https://www.kitchenjiro.co.jp/map/index.html
  python $F extras uc \
   'https://www.teke8.com/shop/%E4%B8%89%E8%BB%92%E8%8C%B6%E5%B1%8B-%E3%82%82%E3%81%A4%E7%84%BC%E3%81%A6%E3%81%91%E5%85%AB' \
   'https://www.teke8.com/shop/%E6%96%B0%E5%AE%BF%E8%A5%BF%E5%8F%A3-%E3%82%82%E3%81%A4%E7%84%BC%E3%81%A6%E3%81%91%E5%85%AB' \
   'https://www.the3rdburger.com/23ku/the-3rd-burger-%E3%82%A2%E3%83%88%E3%83%AC%E7%AB%B9%E8%8A%9D%E5%BA%97' \
   'https://www.the3rdburger.com/23ku/the-3rd-burger-%E3%82%A2%E3%83%BC%E3%82%AF%E3%83%92%E3%83%AB%E3%82%BA%E3%82%B5%E3%82%A6%E3%82%B9%E3%82%BF%E3%83%AF%E3%83%BC%E5%BA%97' \
   'https://www.the3rdburger.com/23ku/the-3rd-burger-%E6%96%B0%E5%AE%BF%E5%A4%A7%E3%82%AC%E3%83%BC%E3%83%89%E5%BA%97' \
   'https://www.the3rdburger.com/23ku/the-3rd-burger-%E8%99%8E%E3%83%8E%E9%96%80%E3%83%92%E3%83%AB%E3%82%BA%E3%83%93%E3%82%B8%E3%83%8D%E3%82%B9%E3%82%BF%E3%83%AF%E3%83%BC%E5%BA%97' \
   'https://www.the3rdburger.com/23ku/the-3rd-burger-otemachi-one%E5%BA%97' \
   'https://www.kaisendon-shintaro.com/shop' ) > out/extras.log 2>&1 &
wait
# 店舗の中身は公開のログに出さない(件数だけ)
wc -l out/*.log
