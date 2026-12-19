#!/bin/bash
# この作業ブランチでワークフローが実行する手順(push のたびに書き換える)
set -x
python fetchers/fivec_recon.py fetchers/fivec_urls.txt
