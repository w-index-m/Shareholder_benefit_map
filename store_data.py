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
# 地図に載せていない会社のブランド名(Google マップで「駅名 ブランド名」を探すリンクに使う)
GMAP_BRANDS_CSV = DATA_DIR / "gmap_brands.csv"
COMPANY_GROUPS_CSV = DATA_DIR / "company_groups.csv"
# 地図に載せていない会社の、公式の店舗検索を都道府県・場所で絞るリンクの決まり
SEARCH_LINKS_CSV = DATA_DIR / "search_links.csv"
# 自分用の CSV(.gitignore 済み)。公開できない会社の店舗はここに置くと手元でだけ出る。
PRIVATE_DIR = DATA_DIR / "private"

# 先頭の4列は「会社,店舗名,住所,電話番号」。その後ろに補足の列。
STORE_COLUMNS = [
    "会社", "店舗名", "住所", "電話番号",
    "都道府県", "ブランド", "緯度", "経度", "利用可否", "備考",
]

# 公開: 「可」= 店舗 CSV をリポジトリに置き、公開アプリに出す。
#       「不可」= 規約で転載が禁じられている会社。リポジトリには置かず、公開アプリでは
#                 公式の店舗検索(店舗一覧URL)へのリンクだけを出す。空は「可」と同じ。
COMPANY_COLUMNS = [
    "会社", "正式名称", "店舗一覧URL", "基準日", "店舗数", "更新日", "公開",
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


def pref_code(pref: str) -> str:
    """都道府県名 → JIS の2桁(東京都 → "13")。PREFS は JIS の順。"""
    return f"{PREFS.index(pref) + 1:02d}" if pref in PREFS else ""


def load_search_links() -> dict[str, list[dict]]:
    """会社 → [{ラベル, 都道府県URL, 近くURL, 全体URL}]。書いていない会社は店舗一覧URLだけを使う。"""
    out: dict[str, list[dict]] = {}
    for r in read_csv(SEARCH_LINKS_CSV):
        out.setdefault(r["会社"], []).append(r)
    return out


def load_gmap_brands() -> list[dict]:
    """[{会社, ブランド, 最初から選ぶ, 会社を選んだら選ぶ}]。Google マップ検索に使うブランド名(店舗データではない)。"""
    return [r for r in read_csv(GMAP_BRANDS_CSV) if r.get("ブランド")]


def load_company_groups() -> dict[str, str]:
    """{会社: くくり}(例: 持ち帰り・中食)。同じくくりの会社は Google マップの同じボタンで探す。"""
    if not COMPANY_GROUPS_CSV.exists():
        return {}
    return {r["会社"]: r["くくり"] for r in read_csv(COMPANY_GROUPS_CSV) if r.get("会社") and r.get("くくり")}


def load_company_extra_terms() -> dict[str, list[str]]:
    """{会社: [一緒に探す語]}(company_groups.csv の「一緒に探す」、| で区切る)。
    例: ロック・フィールドは「RF1/いとはん/ベジテリア」のように店名が続く店があるので、
    「RF 1」だけのボタンのほかに「RF 1かいとはんかベジテリア」のボタンも出す。"""
    if not COMPANY_GROUPS_CSV.exists():
        return {}
    out = {}
    for r in read_csv(COMPANY_GROUPS_CSV):
        ws = [w.strip() for w in (r.get("一緒に探す") or "").split("|") if w.strip()]
        if r.get("会社") and ws:
            out[r["会社"]] = ws
    return out


def gmap_search_url(brand: str, place_name: str = "", here=None, zoom: int = 15) -> str:
    """Google マップで brand を探す URL(API キー不要)。
    place_name(例: 横浜駅)があれば「横浜駅 松屋」で検索、無ければ here(緯度, 経度)を中心に検索する。"""
    from urllib.parse import quote
    if place_name:
        return "https://www.google.com/maps/search/?api=1&query=" + quote(f"{place_name} {brand}")
    lat, lon = here
    return f"https://www.google.com/maps/search/{quote(brand)}/@{lat:.5f},{lon:.5f},{zoom}z"


def gmap_embed_url(key: str, query: str, here=None, zoom: int = 15) -> str:
    """Maps Embed API(search モード)の埋め込み URL。鍵は Streamlit Secrets から渡す。"""
    from urllib.parse import urlencode
    params = {"key": key, "q": query}
    if here:
        params.update(center=f"{here[0]:.5f},{here[1]:.5f}", zoom=str(zoom))
    return "https://www.google.com/maps/embed/v1/search?" + urlencode(params)


OVERPASS_URLS = ["https://overpass-api.de/api/interpreter",
                 "https://overpass.kumi.systems/api/interpreter"]
OVERPASS_UA = "ShareholderBenefitMap/7.0 (store pins; github.com/w-index-m/Shareholder_benefit_map)"
# 店として扱う OpenStreetMap のタグ(ATM や銀行、看板だけのものは外す)
_OSM_AMENITY = {"restaurant", "fast_food", "cafe", "bar", "pub", "food_court", "ice_cream", "pharmacy",
                "marketplace"}


def _ere(t: str) -> str:
    """Overpass の正規表現用に記号を逃がす。"""
    # Overpass の文字列では「\\」と書くと「\」1つになるので、正規表現の「\.」は「\\.」と書く
    return "".join("\\\\" + ch if ch in ".^$*+?()[]{}|\\" else ch for ch in t)


def overpass_query_text(lat: float, lon: float, radius_km: float, brands: list[str]) -> str:
    alt = "|".join(_ere(b) for b in brands)
    r = int(radius_km * 1000)
    a = f"(around:{r},{lat:.5f},{lon:.5f})"
    return (f'[out:json][timeout:25];(nwr{a}["brand"~"^({alt})"];nwr{a}["brand:ja"~"^({alt})"];'
            f'nwr{a}["name"~"^({alt})"];nwr{a}["name:ja"~"^({alt})"];);out center tags;')


def match_osm_brand(tags: dict, brands: list[str]) -> str:
    """OpenStreetMap の要素のタグから、どのブランドの店かを返す(長い名前を先に照らす)。合わなければ空。"""
    if not (tags.get("shop") or tags.get("amenity") in _OSM_AMENITY):
        return ""
    for b in sorted(brands, key=len, reverse=True):
        for k in ("brand:ja", "brand", "name:ja", "name"):
            v = (tags.get(k) or "").strip()
            if v == b or v.startswith(b):
                return b
    return ""


def osm_stores(lat: float, lon: float, radius_km: float, brands: list[str], timeout: int = 30) -> list[dict]:
    """半径の中のブランドの店を OpenStreetMap(Overpass API)から取る。[{ブランド, 店舗名, 緯度, 経度}]。
    つながらないときは例外(OverpassError)。"""
    import json
    import urllib.parse
    import urllib.request
    q = overpass_query_text(lat, lon, radius_km, brands)
    last = None
    for url in OVERPASS_URLS:
        try:
            req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": q}).encode(),
                                         headers={"User-Agent": OVERPASS_UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.loads(r.read())
            break
        except Exception as e:  # 次のサーバーを試す
            last = e
    else:
        raise OverpassError(str(last))
    out, seen = [], set()
    for el in data.get("elements", []):
        tags = el.get("tags") or {}
        b = match_osm_brand(tags, brands)
        if not b:
            continue
        la = el.get("lat") or (el.get("center") or {}).get("lat")
        lo = el.get("lon") or (el.get("center") or {}).get("lon")
        if la is None or lo is None:
            continue
        k = (round(la, 4), round(lo, 4), b)
        if k in seen:
            continue
        seen.add(k)
        out.append({"ブランド": b, "店舗名": tags.get("name:ja") or tags.get("name") or b,
                    "緯度": float(la), "経度": float(lo)})
    return out


class OverpassError(Exception):
    pass


def is_public(company: dict) -> bool:
    return (company.get("公開") or "可").strip() != "不可"


def load_all_stores(include_private: bool = True) -> list[dict]:
    """data/stores/*.csv(と、あれば data/private/ 以下の *.csv)を全部読む。

    会社の並びは companies.csv の順。data/private/ の行には「_手元」印を付ける。
    """
    order = {c["会社"]: i for i, c in enumerate(load_companies())}

    def key(p: Path):
        return (order.get(p.stem, 999), p.stem)

    rows: list[dict] = []
    for p in sorted(STORES_DIR.glob("*.csv"), key=key):
        rows.extend(read_csv(p))
    if include_private and PRIVATE_DIR.exists():
        for p in sorted(PRIVATE_DIR.rglob("*.csv"), key=key):
            for r in read_csv(p):
                if r.get("会社") and r.get("店舗名"):
                    r["_手元"] = "1"
                    rows.append(r)
    return rows


def fetch_private_stores(repo: str, path: str, token: str, ref: str = "") -> list[dict]:
    """非公開の GitHub リポジトリから店舗 CSV を読む(公開できない会社の自分用データ)。

    repo: "owner/name"、path: CSV を置いたフォルダ(例 "stores")、token: 読み取り専用のトークン。
    フォルダ直下の *.csv を全部読み、行に「_手元」印を付ける。
    失敗したときは PrivateDataError(HTTP の番号だけを持つ。トークンは含めない)。
    """
    import csv as _csv
    import io
    import json
    import urllib.error
    import urllib.parse
    import urllib.request

    def get(url: str, raw: bool) -> bytes:
        req = urllib.request.Request(url, headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github.raw" if raw else "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "ShareholderBenefitMap",
        })
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            raise PrivateDataError(e.code) from None
        except Exception:
            raise PrivateDataError(0) from None

    q = f"?ref={urllib.parse.quote(ref)}" if ref else ""
    base = f"https://api.github.com/repos/{repo}/contents/"
    listing = json.loads(get(base + urllib.parse.quote(path.strip("/")) + q, raw=False))
    if isinstance(listing, dict):  # path が1つのファイルを指している
        listing = [listing]
    rows: list[dict] = []
    for item in sorted(listing, key=lambda x: x.get("name", "")):
        if item.get("type") != "file" or not item.get("name", "").lower().endswith(".csv"):
            continue
        text = get(base + urllib.parse.quote(item["path"]) + q, raw=True).decode("utf-8-sig")
        for r in _csv.DictReader(io.StringIO(text)):
            if r.get("会社") and r.get("店舗名"):
                r["_手元"] = "1"
                rows.append(r)
    return rows


class PrivateDataError(Exception):
    """非公開データを読めなかった。status は HTTP の番号(通信できなければ 0)。"""

    def __init__(self, status: int):
        super().__init__(f"HTTP {status}" if status else "通信できませんでした")
        self.status = status

