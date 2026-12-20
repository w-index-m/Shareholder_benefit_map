"""
株主優待 近隣店舗マップ v12
- 店舗は data/stores/<会社>.csv(緯度経度つき)を読む。PDF を毎回読まないので速い。
- 全店舗を地図のピンで表示(会社ごとに色分け、密集地はまとめ表示)。
- 基準の場所は「駅名・地名で入力」か「地図をクリック」。そこから 1/3/5/10/20 km 以内を
  円で示し、その中の店舗を近い順に一覧にする。
- PDF のアップロードは任意の追加機能(緯度経度は市区町村の中心のおおよそ)。
- 規約で転載が禁じられている会社(companies.csv の 公開=不可)は、公開アプリでは公式の
  店舗検索へのリンクだけを出す。data/private/ に置いた CSV や、サイドバーで読み込んだ
  CSV があれば、その会社のピンも出す(自分用)。
"""
from __future__ import annotations

import hmac
import json
import html
import math
import time
import urllib.parse

import folium
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from folium.plugins import FastMarkerCluster, MarkerCluster
from streamlit_folium import st_folium

from area_coords import AREA_COORDS, get_station_info, haversine, pick_osm_station
from store_data import (STORE_COLUMNS, PrivateDataError, fetch_private_stores, is_public,
                        OverpassError, load_all_stores, load_companies, load_company_extra_terms, load_company_groups, load_gmap_brands, load_search_links,
                        osm_stores,
                        gmap_embed_url, gmap_search_url, pref_code)

st.set_page_config(page_title="株主優待 近隣店舗マップ", page_icon="🎫", layout="wide")

# folium.Icon で使える色(会社ごとに順番に割り当てる)
PIN_COLORS = ["blue", "red", "green", "purple", "orange", "darkred",
              "cadetblue", "darkgreen", "darkblue", "pink", "gray", "darkpurple", "lightred"]
# 黒は OpenStreetMap で見つけた店(地図に載せていない会社)のピンに使うので、会社の色には使わない
HEX = {"blue": "#38aadd", "red": "#d63e2a", "green": "#72b026", "purple": "#d252b9",
       "orange": "#f69730", "darkred": "#a23336", "cadetblue": "#436978",
       "darkgreen": "#728224", "darkblue": "#0067a3", "pink": "#ff91ea",
       "gray": "#575757", "darkpurple": "#5b396b", "lightred": "#ff8e7f", "black": "#303030"}
RADII = [1, 3, 5, 10, 20]
DEFAULT_PLACE = "川崎駅"  # 開いたときの基準の場所
JAPAN = (36.2, 138.3)

st.markdown("""
<style>
.store-card{background:#fff;border:1px solid #e0e0e0;border-left:5px solid var(--c);
  border-radius:6px;padding:8px 12px;margin:6px 0}
.store-name{font-weight:700;color:#202124}
.store-addr{font-size:.88em;color:#444;margin-top:2px}
.store-tel{font-size:.85em;color:#666}
.badge{display:inline-block;font-size:.75em;padding:1px 6px;border-radius:9px;color:#fff;
  margin-right:6px;vertical-align:middle}
.dist{float:right;font-weight:700;color:#1a73e8}
.warn{font-size:.8em;color:#b3261e}
.legend span{display:inline-block;margin-right:12px;font-size:.9em}
.legend i{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:4px;
  vertical-align:middle}
</style>
""", unsafe_allow_html=True)


# ── データ ─────────────────────────────────────────────────
@st.cache_data(show_spinner=False)
def load_data():
    return load_all_stores(), load_companies()


def approx_coord(pref: str, address: str):
    """緯度経度が無い店の、市区町村の中心でのおおよその位置。"""
    addr = address[len(pref):] if pref and address.startswith(pref) else address
    best = max((k for k in AREA_COORDS if addr.startswith(k)), key=len, default=None)
    return AREA_COORDS.get(best) if best else None


@st.cache_data(show_spinner=False, ttl=24 * 3600)
@st.cache_data(ttl=7 * 24 * 3600, show_spinner=False)
def _osm_station(name: str, near=None):
    """OpenStreetMap で「<name>駅」の駅の位置を探す(駅として登録されたものだけ)。"""
    try:
        import json
        import urllib.request
        q = urllib.parse.urlencode({"q": f"{name}駅", "format": "jsonv2", "limit": 20, "countrycodes": "jp",
                                    "accept-language": "ja"})
        req = urllib.request.Request("https://nominatim.openstreetmap.org/search?" + q,
                                     headers={"User-Agent": "ShareholderBenefitMap/7.0 (station lookup)"})
        with urllib.request.urlopen(req, timeout=8) as r:
            p = pick_osm_station(json.loads(r.read()), name, near)
            # 内蔵のおおよその値から 30km 以上離れていれば、別の同じ名前の駅とみなす
            return p if p and (near is None or haversine(*p, *near) < 30) else None
    except Exception:
        pass
    return None


def lookup_place(q: str):
    """駅名・地名 → (lat, lon, どうやって見つけたか)。駅なら3つ目は「…の駅の位置」で始まる。"""
    q = q.strip()
    if not q:
        return None
    info = get_station_info(q)
    if info and info[2] == "OpenStreetMap":
        return (info[0], info[1], "駅の位置・OpenStreetMap")
    name = q.removesuffix("駅")
    osm = _osm_station(name, (info[0], info[1]) if info else None) if name else None
    if osm:
        return (*osm, "駅の位置・OpenStreetMap")
    if info:  # 通信できないときは内蔵の一覧(おおよその位置)
        return (info[0], info[1], "駅の位置・内蔵のおおよその値")
    area = AREA_COORDS.get(q) or next((v for k, v in AREA_COORDS.items() if k.endswith(q)), None)
    if area:
        return (*area, "市区町村の中心")
    try:  # 内蔵に無い駅・地名は OpenStreetMap で探す
        from geocoder import geocode_single
        r = geocode_single(q)
        if r:
            return (*r, "OpenStreetMap")
    except Exception:
        pass
    return None


def _url(c: dict) -> str:
    return urllib.parse.quote(c["店舗一覧URL"], safe=":/?=&")


def parse_uploads(files):
    rows = []
    for f in files:
        try:
            if f.name.lower().endswith(".csv"):
                df = pd.read_csv(f, dtype=str, encoding="utf-8-sig").fillna("")
                missing = [c for c in ("会社", "店舗名", "住所") if c not in df.columns]
                if missing:
                    st.sidebar.error(f"❌ {f.name}: 列 {'・'.join(missing)} がありません")
                    continue
                for r in df.to_dict("records"):
                    r["_手元"] = "1"
                    rows.append(r)
            else:
                from pdf_parser import extract_stores_from_pdf
                rows.extend(extract_stores_from_pdf(f, source_type="upload"))
        except Exception as e:
            st.sidebar.error(f"❌ {f.name}: {e}")
    return rows


def private_config() -> dict | None:
    """Streamlit の Secrets の [private_data]。無ければ None(ローカルは data/private/ を使う)。"""
    try:
        cfg = st.secrets.get("private_data")
    except Exception:  # secrets.toml が無い
        return None
    if not cfg or not all(cfg.get(k) for k in ("repo", "token", "password")):
        return None
    return dict(cfg)


@st.cache_data(ttl=3600, show_spinner="自分用のデータを読み込み中…")
def load_private(repo: str, path: str, ref: str, _token: str) -> list[dict]:
    # _token は先頭の _ でキャッシュのキーに入らない(値をどこにも残さない)
    return fetch_private_stores(repo, path, _token, ref)


PM_DAYS = 30


def _pm_key(cfg: dict) -> bytes:
    # 覚える印の鍵。パスワードかトークンを変えると、前に覚えた印は使えなくなる
    base = str(cfg.get("remember_secret") or f"{cfg['password']}|{cfg['token']}")
    return hmac.new(base.encode(), b"private-mode", "sha256").digest()


def pm_make(cfg: dict, now: float | None = None) -> str:
    exp = int((now or time.time()) + PM_DAYS * 86400)
    sig = hmac.new(_pm_key(cfg), str(exp).encode(), "sha256").hexdigest()[:32]
    return f"{exp}.{sig}"


def pm_check(cfg: dict, tok: str, now: float | None = None) -> bool:
    try:
        exp_s, sig = str(tok).split(".", 1)
        exp = int(exp_s)
    except (ValueError, TypeError):
        return False
    if exp < (now or time.time()):
        return False
    good = hmac.new(_pm_key(cfg), str(exp).encode(), "sha256").hexdigest()[:32]
    return hmac.compare_digest(sig, good)


stores, companies = load_data()

# ── サイドバー(絞り込み) ───────────────────────────────────
with st.sidebar:
    # ── プライベートモード(Secrets に [private_data] があるときだけ出る) ──
    cfg = private_config()
    if cfg:
        tok = st.query_params.get("pm", "")
        if not st.session_state.get("private_ok") and tok and pm_check(cfg, tok):
            st.session_state["private_ok"] = True
        with st.container(border=True):
            if st.session_state.get("private_ok"):
                st.markdown("**🔓 プライベートモード中**")
                try:
                    priv = load_private(cfg["repo"], cfg.get("path", "stores"),
                                        cfg.get("ref", ""), cfg["token"])
                    stores = stores + priv
                    st.caption(f"地図に載せていない会社の {len(priv):,} 店も出しています。")
                except PrivateDataError as e:
                    hint = {401: "トークンが違うか期限切れです", 403: "トークンにこのリポジトリを読む権限がありません",
                            404: "リポジトリか path が見つかりません(トークンの対象リポジトリも確認)"}
                    st.error(f"データを読めませんでした({e})。{hint.get(e.status, '')}")
                if st.button("ログアウト", key="pm_logout", use_container_width=True):
                    st.session_state["private_ok"] = False
                    if "pm" in st.query_params:
                        del st.query_params["pm"]
                    st.rerun()
            else:
                with st.form("pm_form", clear_on_submit=True, border=False):
                    pw = st.text_input("🔒 プライベートモード", type="password", placeholder="パスワード")
                    remember = st.checkbox(f"この端末で{PM_DAYS}日覚える", value=True,
                                           help="入ったあとのページをブックマーク(ホーム画面に追加)すると、"
                                                "その URL から開いたときは入れ直さなくて済みます。")
                    sent = st.form_submit_button("入る", use_container_width=True)
                if sent and pw:
                    if hmac.compare_digest(pw.encode(), str(cfg["password"]).encode()):
                        st.session_state["private_ok"] = True
                        if remember:
                            st.query_params["pm"] = pm_make(cfg)
                        st.rerun()
                    else:
                        st.error("パスワードが違います")
        if st.session_state.get("private_ok") and "pm" in st.query_params:
            st.caption("このページの URL には入った印が付いています。人に送らないでください。")

    st.header("🔍 絞り込み")
    with st.expander("📄 CSV・PDF を追加で読み込む(任意・自分用)"):
        uploaded = st.file_uploader("店舗の CSV(data/stores と同じ列)か、店舗一覧 PDF",
                                    type=["csv", "pdf"], accept_multiple_files=True)
        st.caption("読み込んだ分はこの画面の中だけで使い、どこにも保存しません。"
                   "PDF は位置が市区町村の中心のおおよそになります。")
    if uploaded:
        stores = stores + parse_uploads(uploaded)

    company_names = list(dict.fromkeys([c["会社"] for c in companies] + [s["会社"] for s in stores]))
    color_of = {c: PIN_COLORS[i % len(PIN_COLORS)] for i, c in enumerate(company_names)}
    sel_companies = st.multiselect("会社", company_names, default=company_names)
    prefs = list(dict.fromkeys(s["都道府県"] for s in stores if s.get("都道府県")))
    sel_prefs = st.multiselect("都道府県(空ならすべて)", prefs)
    brands = sorted({s.get("ブランド", "") for s in stores
                     if s["会社"] in sel_companies and s.get("ブランド")})
    sel_brands = st.multiselect("ブランド(空ならすべて)", brands)
    word = st.text_input("店名・住所のことばで絞る", placeholder="例：イオンモール、渋谷")
    hide_ng = st.checkbox("優待券が使えない店を隠す", value=True)

    st.divider()
    st.subheader("出典")
    lines = [f"- [{c['会社']}]({_url(c)}) {c.get('基準日') or '-'} 現在・{c.get('店舗数') or '-'} 店"
             for c in companies if is_public(c)]
    st.markdown("\n".join(lines))
    hidden = [c for c in companies if not is_public(c)]
    if hidden:
        st.caption("規約により地図に載せていない会社(名前を押すと公式の店舗検索): "
                   + "・".join(f"[{c['会社']}]({_url(c)})" for c in hidden))

if not stores:
    st.title("🎫 株主優待 近隣店舗マップ")
    st.info("data/stores/ に店舗の CSV がありません。README の「店舗一覧の作り直し」を見てください。")
    st.stop()

# ── 店舗の絞り込みと位置 ─────────────────────────────────────
rows = []
for s in stores:
    if s["会社"] not in sel_companies:
        continue
    if sel_prefs and s.get("都道府県") not in sel_prefs:
        continue
    if hide_ng and s.get("利用可否") == "不可":
        continue
    if sel_brands and s.get("ブランド") not in sel_brands:
        continue
    if word and not any(word in s.get(k, "") for k in ("店舗名", "ブランド", "住所")):
        continue
    r = dict(s)
    try:
        r["lat"], r["lon"], r["approx"] = float(s["緯度"]), float(s["経度"]), False
    except (KeyError, TypeError, ValueError):
        c = approx_coord(s.get("都道府県", ""), s.get("住所", ""))
        r["lat"], r["lon"], r["approx"] = (c[0], c[1], True) if c else (None, None, True)
    rows.append(r)

# ── 基準の場所と半径 ─────────────────────────────────────────
st.title("🎫 株主優待 近隣店舗マップ")
c1, c2, c3 = st.columns([1.2, 2, 1.6])
with c1:
    mode = st.radio("基準の場所", ["駅名・地名", "地図をクリック"], horizontal=True)
with c2:
    if mode == "駅名・地名":
        place = st.text_input("駅名・地名", value=DEFAULT_PLACE, placeholder="例：矢向、新宿、川崎市幸区",
                              label_visibility="collapsed")
    else:
        place = ""
        st.caption("地図の上で、基準にしたい場所をクリックしてください。")
with c3:
    radius = st.radio("半径", RADII, index=1, horizontal=True, format_func=lambda r: f"{r}km")

base = None
base_label = ""
base_src = ""  # 中心の座標の出どころ(画面に出す)
base_name = ""  # リンクの文字に使う短い名前(例: 新宿駅)
if mode == "駅名・地名" and place.strip():
    found = lookup_place(place)
    if found:
        base = (found[0], found[1])
        q = place.strip()
        base_name = q if not found[2].startswith("駅の位置") or q.endswith("駅") else q + "駅"
        base_label = base_name
        base_src = found[2]
    else:
        st.warning(f"「{place}」の場所が見つかりませんでした。駅名や市区町村名で試すか、地図をクリックしてください。")
elif mode == "地図をクリック" and st.session_state.get("clicked"):
    base = st.session_state["clicked"]
    base_label = f"クリックした地点({base[0]:.4f}, {base[1]:.4f})"
    base_name = "クリックした地点"

if base:
    for r in rows:
        r["dist"] = haversine(base[0], base[1], r["lat"], r["lon"]) if r["lat"] is not None else None
    near = sorted((r for r in rows if r["dist"] is not None and r["dist"] <= radius),
                  key=lambda r: r["dist"])
    shown = near
else:
    near = []
    shown = [r for r in rows if r["lat"] is not None]

# 公開できない会社で、手元のデータも無いときは公式の店舗検索へのリンクを出す
# (1社ずつではなく、まとめて1行で出す)
loaded = {r["会社"] for r in rows} | {s["会社"] for s in stores}
link_only = [c for c in companies
             if c["会社"] in sel_companies and not is_public(c) and c["会社"] not in loaded]
# 案内は地図の下(リンクの表)にまとめる

# 地図に載せていない会社のブランド名(Google マップと OpenStreetMap で探すのに使う。店舗データではない)
link_names = {c["会社"] for c in link_only}
gmap_brands = [b for b in load_gmap_brands() if b["会社"] in link_names]
gmap_cos = list(dict.fromkeys(b["会社"] for b in gmap_brands))


def _picked_brands() -> tuple[list[str], list[str]]:
    """選んでいる会社とブランド(地図の下の選択欄の値。まだ無ければ全部)。"""
    cos = [c for c in (st.session_state.get("gmap_cos") or gmap_cos) if c in gmap_cos] \
        if "gmap_cos" in st.session_state else gmap_cos
    opts = [b["ブランド"] for c in cos for b in gmap_brands if b["会社"] == c]
    picked = st.session_state.get("gmap_brands_" + "|".join(cos), opts)
    return cos, [w for w in picked if w in opts]


@st.cache_data(ttl=1800, show_spinner=False)
def _osm_cached(lat: float, lon: float, radius_km: float, brands: tuple[str, ...]):
    return osm_stores(lat, lon, radius_km, list(brands))


osm_found, osm_error = [], ""
if base and gmap_brands and st.session_state.get("osm_on"):
    _cos, _brands = _picked_brands()
    if _brands:
        try:
            with st.spinner("OpenStreetMap で近くの店を探しています…"):
                osm_found = _osm_cached(round(base[0], 4), round(base[1], 4), float(radius), tuple(_brands))
        except OverpassError:
            osm_error = "OpenStreetMap につながらなかったため、店を出せませんでした。少し待ってから試してください。"
        brand_co = {b["ブランド"]: b["会社"] for b in gmap_brands}
        for o in osm_found:
            o["会社"] = brand_co.get(o["ブランド"], "")
            o["dist"] = haversine(base[0], base[1], o["緯度"], o["経度"])
        osm_found = [o for o in osm_found if o["dist"] <= radius]

# ── 地図 ─────────────────────────────────────────────────────
def popup_html(r) -> str:
    e = html.escape
    gmap = "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(
        f"{r['店舗名']} {r.get('都道府県', '')}{r['住所']}")
    tel = r.get("電話番号", "")
    lines = [
        f"<span style='color:{HEX[color_of[r['会社']]]};font-weight:700'>{e(r['会社'])}</span>",
        f"<b style='font-size:14px'>{e(r['店舗名'])}</b>",
        f"{e(r.get('都道府県', ''))}{e(r['住所'])}",
        f"📞 <a href='tel:{e(tel)}'>{e(tel)}</a>" if tel else "",
        f"📏 {r['dist']:.1f} km" if r.get("dist") is not None else "",
        f"<span style='color:#b3261e'>⚠ {e(r['利用可否'])}: {e(r.get('備考', ''))}</span>"
        if r.get("利用可否") not in ("", "可") else "",
        "<i style='color:#888'>位置はおおよそ(市区町村の中心)</i>" if r["approx"] else "",
        "<i style='color:#888'>自分用のデータ(ほかの人には出ません)</i>" if r.get("_手元") else "",
        f"<a href='{gmap}' target='_blank'>Googleマップで開く</a>",
    ]
    return "<br>".join(x for x in lines if x)


def fit_zoom(lat: float, radius_km: float, px: int = 520) -> int:
    """半径の円(直径)が地図の高さ px にちょうど収まるズーム。"""
    m_per_px = radius_km * 2000 * 1.15 / px  # 少し余白を残す
    z = math.log2(156543.03 * math.cos(math.radians(lat)) / m_per_px)
    return max(3, min(17, int(z)))


center = base or JAPAN
zoom = fit_zoom(base[0], radius) if base else 5
m = folium.Map(location=center, zoom_start=zoom, tiles="OpenStreetMap", control_scale=True)
if base:
    folium.Circle(base, radius=radius * 1000, color="#1a73e8", weight=2,
                  fill=True, fill_opacity=0.06).add_to(m)
    folium.Marker(base, tooltip="基準の場所", icon=folium.Icon(color="black", icon="star")).add_to(m)

# ピンが多いとき(駅を選ぶ前の全店など)は、1本ずつ folium のピンを作ると数十秒かかるので、
# 店の情報だけを軽い配列で渡し、ブラウザの側でピンと吹き出しを作る(FastMarkerCluster)
MANY = 300
if len(shown) > MANY:
    cos_idx = {c: i for i, c in enumerate(dict.fromkeys(r["会社"] for r in shown))}
    co_list = [[c, HEX[color_of[c]]] for c in cos_idx]

    def _row(r):
        return [round(r["lat"], 5), round(r["lon"], 5), r["店舗名"], cos_idx[r["会社"]],
                f"{r.get('都道府県', '')}{r['住所']}", r.get("電話番号", "")]
    FastMarkerCluster(
        data=[_row(r) for r in shown],
        options={"disableClusteringAtZoom": 13, "maxClusterRadius": 45, "chunkedLoading": True},
        callback="""
function (row) {
  var CO = __CO__;
  var co = CO[row[3]];
  var esc = function (t) { var d = document.createElement('div'); d.textContent = t || ''; return d.innerHTML; };
  var icon = L.divIcon({className: '', iconSize: [14, 14],
    html: '<div style="width:14px;height:14px;border-radius:50%;background:' + co[1] +
          ;border:2px solid #fff;box-shadow:0 0 2px rgba(0,0,0,.5)"></div>'});
  var m = L.marker(new L.LatLng(row[0], row[1]), {icon: icon});
  m.bindTooltip(esc(row[2]));
  m.bindPopup('<span style="color:' + co[1] + ';font-weight:700">' + esc(co[0]) + '</span><br>' +
    '<b style="font-size:14px">' + esc(row[2]) + '</b><br>' + esc(row[4]) +
    (row[5] ? '<br>📞 <a href="tel:' + esc(row[5]) + '">' + esc(row[5]) + '</a>' : '') +
    '<br><a href="https://www.google.com/maps/search/?api=1&query=' +
    encodeURIComponent(row[2] + ' ' + row[4]) + '" target="_blank">Googleマップで開く</a>',
    {maxWidth: 300});
  return m;
}""".replace("__CO__", json.dumps(co_list, ensure_ascii=False)),
    ).add_to(m)
else:
    cluster = MarkerCluster(options={"disableClusteringAtZoom": 13, "maxClusterRadius": 45}).add_to(m)
    for r in shown:
        folium.Marker(
            (r["lat"], r["lon"]),
            tooltip=r["店舗名"],
            popup=folium.Popup(popup_html(r), max_width=300),
            icon=folium.Icon(color=color_of[r["会社"]],
                             icon="cutlery" if not r["approx"] else "question-sign",
                             prefix="glyphicon"),
        ).add_to(cluster)

if osm_found:  # OpenStreetMap で見つけた店(地図に載せていない会社)。黒いピンで重ねる
    fg = folium.FeatureGroup(name="OpenStreetMap の店").add_to(m)
    for o in osm_found:
        gq = urllib.parse.quote(o["店舗名"])
        folium.Marker(
            (o["緯度"], o["経度"]), tooltip=f"{o['店舗名']}(OpenStreetMap)",
            popup=folium.Popup(
                f"<b>{html.escape(o['会社'])}</b><br><b style='font-size:14px'>{html.escape(o['店舗名'])}</b><br>"
                f"📏 {o['dist']:.1f} km<br><a href='https://www.google.com/maps/search/{gq}/@{o['緯度']:.5f},"
                f"{o['経度']:.5f},17z' target='_blank'>Googleマップで開く</a><br>"
                "<i style='color:#888'>© OpenStreetMap contributors</i>", max_width=300),
            icon=folium.Icon(color="black", icon="shopping-cart", prefix="glyphicon"),
        ).add_to(fg)

legend = "".join(f"<span><i style='background:{HEX[color_of[c]]}'></i>{html.escape(c)}</span>"
                 for c in sel_companies if c not in {x["会社"] for x in link_only})
if osm_found:
    legend += "<span><i style='background:#303030'></i>OpenStreetMap の店(地図に載せていない会社)</span>"
st.markdown(f"<div class='legend'>{legend}</div>", unsafe_allow_html=True)

# center と zoom を渡すと、駅名を入れ直したり地図をクリックしたりしたときに、
# 地図がその場所へ移って半径に合わせて拡大される(渡さないと前の表示のまま残る)
with st.spinner("地図を作っています…"):
    out = st_folium(m, height=560, use_container_width=True, key="map",
                    center=center, zoom=zoom,
                    returned_objects=["last_clicked"])
if mode == "地図をクリック" and out and out.get("last_clicked"):
    pt = (out["last_clicked"]["lat"], out["last_clicked"]["lng"])
    if pt != st.session_state.get("clicked"):
        st.session_state["clicked"] = pt
        st.rerun()

# ── 地図に載せていない会社の、公式の店舗検索へのリンク ──────────────────
SHOW_PREFS = ["神奈川県", "東京都"]


def base_pref(pt) -> str:
    """基準の場所の都道府県。いちばん近い店(30km 以内)の都道府県で決める(通信しない)。"""
    best, best_d = "", 30.0
    for s in stores:
        try:
            d = haversine(pt[0], pt[1], float(s["緯度"]), float(s["経度"]))
        except (KeyError, TypeError, ValueError):
            continue
        if d < best_d and s.get("都道府県"):
            best, best_d = s["都道府県"], d
    return best


def link_cells(company: dict, here, here_pref: str) -> list[tuple[str, str]]:
    """(リンクの文字, URL) を返す。here があれば 近く → 都道府県 → 全体、無ければ神奈川・東京。"""
    rules = search_links.get(company["会社"]) or [{"ラベル": "", "都道府県URL": "", "近くURL": "",
                                                  "全体URL": company["店舗一覧URL"]}]
    cells = []
    for r in rules:
        head = f"{r['ラベル']}: " if r.get("ラベル") else ""
        if here:
            if r.get("近くURL"):
                cells.append((f"{head}{base_name}の近く",
                              r["近くURL"].format(lat=f"{here[0]:.5f}", lon=f"{here[1]:.5f}")))
            elif r.get("都道府県URL") and here_pref:
                cells.append((f"{head}{here_pref}の店舗",
                              r["都道府県URL"].format(pref=pref_code(here_pref))))
            else:
                cells.append((f"{head}全国の店舗検索(場所では絞れません)", r["全体URL"]))
        else:
            if r.get("都道府県URL"):
                for p in SHOW_PREFS:
                    cells.append((f"{head}{p}の店舗", r["都道府県URL"].format(pref=pref_code(p))))
            else:
                cells.append((f"{head}全国の店舗検索(都道府県では絞れません)", r["全体URL"]))
    return cells


# ── Google マップで「駅名 ブランド名」を探す(店舗データは持たない) ─────────────────
# 鍵(Streamlit Secrets の [google_maps] embed_key)があれば、Maps Embed API で地図をアプリ内に出す。
# 鍵が無ければ、Google マップを別のタブで開くボタンだけを出す(キー不要)。
GMAP_GROUP = 4  # Google マップの1回の検索に「か」でつなぐ店名の数(試すと4つまで出た)


def _show_iframe(src: str, height: int = 420) -> None:
    if hasattr(st, "iframe"):  # 新しい Streamlit
        st.iframe(src, height=height)
    else:
        components.iframe(src, height=height)


def _embed_key() -> str:
    try:
        return str(st.secrets.get("google_maps", {}).get("embed_key", "") or "")
    except Exception:  # secrets.toml が無いローカル環境
        return ""


if gmap_brands:
    st.markdown("**🗺️ 地図に載せていない会社の店を探す**")
    cos = gmap_cos
    # 選ぶのは会社だけ。最初から全部選んでおき、会社を選べばその会社のブランドが全部入る
    picked_cos = st.pills("会社", cos, default=cos, selection_mode="multi", key="gmap_cos") or []
    btn_area = st.container()  # ボタンは会社の選択のすぐ下に出す(中身は下で決める)
    opts = [b["ブランド"] for c in picked_cos for b in gmap_brands if b["会社"] == c]
    with st.expander("お店を細かく選ぶ"):
        picked = []
        if opts:
            # 会社の選び方が変わったら、ブランドの選択を選び直す(key を変える)
            picked = st.pills("お店(ブランド)", opts, default=opts, selection_mode="multi",
                              key="gmap_brands_" + "|".join(picked_cos)) or []
        extra = st.text_input("ほかのお店(任意・Google マップだけ)", key="gmap_extra",
                              placeholder="お店の名前。例: サイゼリヤ(いくつかならカンマで区切る)")
    # 駅名・地名と同じ語は、お店の名前ではないので外す(例: 「矢向駅」を入れたとき)
    _place = place.strip()
    _skip = {x for x in (_place, _place.removesuffix("駅"), base_name, base_name.removesuffix("駅")) if x}
    extras = [w.strip() for w in extra.replace("、", ",").split(",") if w.strip()]
    words = list(dict.fromkeys(list(picked) + [w for w in extras if w not in _skip]))
    # 会社ごとの主なお店(gmap_brands.csv の各社の最初のブランド)
    main_of = {}
    for b in gmap_brands:
        main_of.setdefault(b["会社"], b["ブランド"])
    # Google マップで当たりやすい書き方(gmap_brands.csv の「検索語」。例: RF1 → 「RF 1」)
    term_of = {b["ブランド"]: (b.get("検索語") or b["ブランド"]) for b in gmap_brands}

    def _q(ws):
        return "か".join(term_of.get(w, w) for w in ws)
    narrowed = set(picked) != set(opts) or bool(extras)  # 「お店を細かく選ぶ」で変えたか
    with btn_area:
        st.toggle("OpenStreetMap の店も上の地図に出す", key="osm_on",
                  help="選んだ会社の店を OpenStreetMap から探して、黒いピンで地図に重ねます。")
        if not base:
            st.caption("駅名を入れるか地図をクリックすると、その近くの店を探せます。")
        elif not words:
            st.caption("探す会社を選んでください。")
        else:
            e = html.escape
            if st.session_state.get("osm_on"):
                if osm_error:
                    st.warning(osm_error)
                else:
                    cnt = {}
                    for o in osm_found:
                        cnt[o["会社"]] = cnt.get(o["会社"], 0) + 1
                    per = "・".join(f"{c} {n}店" for c, n in sorted(cnt.items(), key=lambda x: -x[1]))
                    none = len([c for c in picked_cos if not cnt.get(c)])
                    st.caption(f"OpenStreetMap で見つかった店({radius}km 以内): {len(osm_found)} 店"
                               + (f"({per})" if per else "")
                               + (f"。ほかの {none} 社は0店" if none and per else "")
                               + "。OpenStreetMap に登録されていない店は出ません。"
                               "地図データ © OpenStreetMap contributors(ODbL)")
            gz = fit_zoom(base[0], radius)  # 選んだ半径が収まる拡大の度合い
            where_txt = base_name if mode == "駅名・地名" else "クリックした地点"
            # Google マップは「OR」を扱えず、「か」でつなぐと出るが、試すと4語までが確実だった
            # (20語つなぐと最初の2語しか出なかった)。なので4語ずつのボタンに分ける
            def _chunks(ws):
                return [ws[i:i + GMAP_GROUP] for i in range(0, len(ws), GMAP_GROUP)]
            if narrowed:
                groups = [("", g) for g in _chunks(words)]
            else:
                # 同じくくり(data/company_groups.csv、例: 持ち帰り・中食)の会社は同じボタンにまとめる
                # くくりの中の会社は、会社ごとに別のボタンにして並べる
                # (「RF1か柿安ダイニング」とまとめると柿安ばかり出て RF1 がほとんど出なかったため)
                cat_of = load_company_groups()
                by_cat: dict[str, list[str]] = {}
                rest = []
                for c in picked_cos:
                    if c in main_of:
                        (by_cat.setdefault(cat_of[c], []) if c in cat_of else rest).append(main_of[c])
                # 松屋・吉野家などのボタンを先に、くくりのボタンをあとに並べる
                extra_terms = load_company_extra_terms()
                co_of_main = {main_of[c]: c for c in picked_cos if c in main_of}
                cat_groups = []
                for k, ws in by_cat.items():
                    for w in ws:
                        cat_groups.append((k, [w]))
                        more = extra_terms.get(co_of_main.get(w, ""), [])
                        if more:  # 店名が「RF1/いとはん/…」のように続く店もあるので、まとめた検索も出す
                            cat_groups.append((k, [w] + more[:GMAP_GROUP - 1]))
                groups = [("", g) for g in _chunks(rest)] + cat_groups
            g_words = [w for _, g in groups for w in g]
            bigs = []
            for i, (cat, grp) in enumerate(groups, 1):
                num = f" {i}/{len(groups)}" if len(groups) > 1 else ""
                num += f"({cat})" if cat else ""
                bigs.append(
                    f"<a href='{e(gmap_search_url(_q(grp), '', base, gz))}' target='_blank' rel='noopener' "
                    f"style='display:block;margin:6px 0;padding:12px 16px;border-radius:12px;"
                    f"background:#4f46e5;color:#fff;text-decoration:none;font-weight:700;text-align:center'>"
                    f"🔎 Google マップで探す{num}: {e('・'.join(grp))}</a>")
            SHOW_BIG = 3  # 最初から見せるボタンの数。残りは折りたたむ
            st.markdown("".join(bigs[:SHOW_BIG]), unsafe_allow_html=True)
            if len(bigs) > SHOW_BIG:
                with st.expander(f"残りの Google マップ検索({len(bigs) - SHOW_BIG}本)"):
                    st.markdown("".join(bigs[SHOW_BIG:]), unsafe_allow_html=True)
            st.caption(f"{e(where_txt)}を中心に、選んだ半径に合わせて開きます。1つのボタンで4つの店名まで"
                       "「か」でつないで探します(それより多いと一部しか出ないため)。")
            all_q = _q(g_words[:GMAP_GROUP])
            co_btns = "".join(
                f"<a href='{e(gmap_search_url(_q([main_of[c]]), '', base, gz))}' target='_blank' rel='noopener' "
                f"style='display:inline-block;margin:3px 6px 3px 0;padding:5px 12px;border-radius:16px;"
                f"border:1px solid #c7d2fe;background:#eef2ff;color:#3730a3;text-decoration:none;"
                f"font-size:.9em'>{e(c)}</a>" for c in picked_cos if c in main_of)
            st.markdown(f"<div>{co_btns}</div>", unsafe_allow_html=True)
            key = _embed_key()
            if key:
                _show_iframe(gmap_embed_url(key, all_q, base, gz))
            if len(words) > 1:
                with st.expander("お店ごとに Google マップで探す"):
                    btns = "".join(
                        f"<a href='{e(gmap_search_url(_q([w]), '', base, gz))}' target='_blank' rel='noopener' "
                        f"style='display:inline-block;margin:3px 6px 3px 0;padding:5px 12px;border-radius:16px;"
                        f"border:1px solid #c7d2fe;background:#eef2ff;color:#3730a3;text-decoration:none;"
                        f"font-size:.9em'>{e(w)}</a>" for w in words)
                    st.markdown(f"<div>{btns}</div>", unsafe_allow_html=True)

if link_only:
    search_links = load_search_links()
    here_pref = base_pref(base) if base else ""
    e = html.escape
    trs = []
    for c in link_only:
        links = " ・ ".join(f"<a href='{e(u)}' target='_blank'>{e(t)}</a>"
                            for t, u in link_cells(c, base, here_pref))
        trs.append(f"<tr><td style='white-space:nowrap;padding:2px 10px 2px 0'><b>{e(c['会社'])}</b></td>"
                   f"<td style='padding:2px 0'>{links}</td></tr>")
    where = f"{base_name}の近く" if base else "神奈川県・東京都"
    st.markdown(f"**🔗 地図に載せていない会社の店舗({where}・公式の店舗検索)**", unsafe_allow_html=True)
    st.markdown(f"<table style='font-size:.9em;border:none'>{''.join(trs)}</table>",
                unsafe_allow_html=True)
    st.caption("規約により、これらの会社の店舗は地図に載せていません。自分用の CSV があれば、"
               "左の「CSV・PDF を追加で読み込む」でピンを出せます。")

# ── 一覧 ─────────────────────────────────────────────────────
no_pos = sum(1 for r in rows if r["lat"] is None)
approx_n = sum(1 for r in rows if r["approx"] and r["lat"] is not None)
if base:
    st.subheader(f"📍 {base_label} から {radius}km 以内: {len(near)} 店")
    st.caption(f"中心(地図の ★): {base[0]:.5f}, {base[1]:.5f}"
               + (f"({base_src})" if base_src else "(地図でクリックした地点)"))
else:
    st.subheader(f"全 {len(rows)} 店")
    st.caption("駅名を入れるか地図をクリックすると、そこから近い順に並びます。")
notes = []
if approx_n:
    notes.append(f"{approx_n} 店は緯度経度が未計算のため、市区町村の中心のおおよその位置に置いています(？のピン)。")
if no_pos:
    notes.append(f"{no_pos} 店は位置が分からないため地図に出ていません。")
if notes:
    st.caption(" ".join(notes))

LIMIT = 300
listed = near if base else rows
if listed:
    cards = []
    for r in listed[:LIMIT]:
        e = html.escape
        col = HEX[color_of[r["会社"]]]
        gmap = "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(
            f"{r['店舗名']} {r.get('都道府県', '')}{r['住所']}")
        dist = f"<span class='dist'>{r['dist']:.1f} km</span>" if r.get("dist") is not None else ""
        warn = (f"<div class='warn'>⚠ {e(r['利用可否'])}: {e(r.get('備考', ''))}</div>"
                if r.get("利用可否") not in ("", "可") else "")
        tel = r.get("電話番号", "")
        cards.append(
            f"<div class='store-card' style='--c:{col}'>{dist}"
            f"<span class='badge' style='background:{col}'>{e(r['会社'])}</span>"
            f"<span class='store-name'>{e(r['店舗名'])}</span>"
            f"<div class='store-addr'>📮 {e(r.get('都道府県', ''))}{e(r['住所'])}"
            f" ・ <a href='{gmap}' target='_blank'>地図</a></div>"
            f"<div class='store-tel'>📞 <a href='tel:{e(tel)}'>{e(tel)}</a></div>{warn}</div>")
    st.markdown("".join(cards), unsafe_allow_html=True)
    if len(listed) > LIMIT:
        st.caption(f"ほか {len(listed) - LIMIT} 店。会社・都道府県・半径で絞り込んでください。")

    cols = STORE_COLUMNS + (["距離km"] if base else [])
    df = pd.DataFrame([{**{c: r.get(c, "") for c in STORE_COLUMNS},
                        **({"距離km": round(r["dist"], 2)} if base else {})} for r in listed],
                      columns=cols)
    st.download_button("⬇️ この一覧を CSV でダウンロード",
                       df.to_csv(index=False).encode("utf-8-sig"),
                       file_name="優待店舗.csv", mime="text/csv")
elif base:
    st.info(f"{radius}km 以内に店舗がありません。半径を広げてみてください。")
