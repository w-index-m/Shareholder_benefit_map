"""
store_data.py
店舗 CSV の列の決まりと読み込み。アプリと作り直しスクリプトの両方が使う。

data/
├── companies.csv      会社の一覧(会社・正式名称・店舗一覧の URL・基準日 など)
├── stores/<会社>.csv  会社ごとの店舗一覧(列は STORE_COLUMNS)
└── geocode_cache.csv  住所 → 緯度経度 の控え(作り直しを速くするため)
"""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
STORES_DIR = DATA_DIR / "stores"
COMPANIES_CSV = DATA_DIR / "companies.csv"
GEOCODE_CACHE_CSV = DATA_DIR / "geocode_cache.csv"

# 先頭の4列は「会社,店舗名,住所,電話番号」。その後ろに補足の列。
STORE_COLUMNS = [
    "会社", "店舗名", "住所", "電話番号",
    "都道府県", "ブランド", "緯度", "経度", "利用可否", "備考",
]

COMPANY_COLUMNS = [
    "会社", "正式名称", "店舗一覧URL", "基準日", "店舗数", "更新日",
]

PREFS = [
    "北海道", "青森県", "岩手県", "宮城県", "秋田県", "山形県", "福島県",
    "茨城県", "栃木県", "群馬県", "埼玉県", "千葉県", "東京都", "神奈川県",
    "新潟県", "富山県", "石川県", "福井県", "山梨県", "長野県", "岐阜県",
    "静岡県", "愛知県", "三重県", "滋賀県", "京都府", "大阪府", "兵庫県",
    "奈良県", "和歌山県", "鳥取県", "島根県", "岡山県", "広島県", "山口県",
    "徳島県", "香川県", "愛媛県", "高知県", "福岡県", "佐賀県", "長崎県",
    "熊本県", "大分県", "宮崎県", "鹿児島県", "沖縄県",
]


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in columns})


def load_companies() -> list[dict]:
    return read_csv(COMPANIES_CSV)


def load_all_stores() -> list[dict]:
    """data/stores/*.csv を全部読む(会社の並びは companies.csv の順)。"""
    order = {c["会社"]: i for i, c in enumerate(load_companies())}
    files = sorted(STORES_DIR.glob("*.csv"),
                   key=lambda p: (order.get(p.stem, 999), p.stem))
    rows: list[dict] = []
    for p in files:
        rows.extend(read_csv(p))
    return rows
