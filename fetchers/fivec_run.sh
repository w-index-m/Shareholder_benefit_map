#!/bin/bash
# この作業ブランチでワークフローが実行する手順(push のたびに書き換える)
python fetchers/fivec_recon.py fetchers/fivec_urls.txt
UA="ShareholderBenefitMap/7.0 (+https://github.com/w-index-m/shareholder_benefit_map)"
A=https://www.wdi.co.jp/wpdir/wp-admin/admin-ajax.php
curl -s -A "$UA" -d action=rs_ajax_get_posts -o out/recon/wdi_all.json $A; sleep 2
curl -s -A "$UA" -d action=rs_ajax_get_posts -d 'rs_situation_value[]=71' -o out/recon/wdi_yutai.json $A; sleep 2
curl -s -A "$UA" -d action=rs_ajax_get_posts -d 'rs_brand_value[]=254' -o out/recon/wdi_b254.json $A
ls -la out/recon/wdi_*
