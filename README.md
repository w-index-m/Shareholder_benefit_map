# 🎫 株主優待 近隣店舗マップ

株主優待が使えるお店を、**地図のピン**で表示する Streamlit アプリです。
駅名を入れるか地図をクリックすると、そこから **1 / 3 / 5 / 10 / 20 km** 以内のお店を円で示し、近い順に一覧にします。

- 店舗は会社ごとの CSV(`data/stores/<会社>.csv`)を読みます。PDF を毎回読まないので速く、読み間違いも一度直せば済みます。
- 緯度経度は前もって計算して CSV に入れてあります(GitHub Actions で毎月作り直し)。
- ピンは会社ごとに色分け。密集した場所はまとめて表示し、拡大すると分かれます。ピンを押すと店名・住所・電話番号・会社が出ます。
- 優待券が使えない店(PDF 末尾の注記)は「不可」「一部不可」として印を付け、既定では隠します。

---

## ⚡ 動かし方

```bash
pip install -r requirements.txt
streamlit run app.py
```

ブラウザで `http://localhost:8501` が開きます。Streamlit Community Cloud へもそのままデプロイできます(APIキー不要)。

### 画面の使い方
1. 上の「基準の場所」で **駅名・地名** か **地図をクリック** を選ぶ
2. 駅名を入れる(例: 矢向、新宿、川崎市幸区)か、地図の上をクリックする
3. 半径(初期値 3km)を選ぶ → 円の中のピンと、近い順の一覧が出ます
4. 左のサイドバーで 会社・都道府県・ブランド・ことば で絞り込めます
5. 一覧は CSV でダウンロードできます(距離つき)

駅は `area_coords.py` に入っている主な駅と市区町村を先に探し、無ければ OpenStreetMap で探します。

---

## 📁 データの形

```
data/
├── companies.csv          会社の一覧(どの会社の優待か・出典・基準日)
├── stores/
│   └── クリレス.csv        会社ごとの店舗一覧
├── notes/
│   └── クリレス.txt        PDF 末尾の注記(使えない店・使い方の注意)
└── geocode_cache.csv      住所 → 緯度経度 の控え(作り直しを速くするため)
```

### `data/companies.csv`

| 列 | 例 | 説明 |
|---|---|---|
| 会社 | クリレス | アプリと CSV のファイル名で使う短い名前 |
| 正式名称 | クリエイト・レストランツ・ホールディングス | |
| 店舗一覧URL | https://www.createrestaurants.com/…/HP用店舗一覧（2026年9月30日時点）.pdf | 出典。作り直しのときにここから取ります |
| 基準日 | 2026-09-30 | PDF に書いてある「○年○月○日現在」(自動で入ります) |
| 店舗数 | 947 | 自動で入ります |
| 更新日 | 2026-12-20 | CSV を作った日(自動) |
| 公開 | 可 / 不可 | `不可` は規約で転載が禁じられている会社(下の「公開できない会社」)。規約で禁じられていなくても、同じくくりの会社とそろえてリンクだけにしたいときも `不可` にします(例: 柿安) |

### `data/stores/<会社>.csv`(1行目は見出し、UTF-8 BOM つき)

```
会社,店舗名,住所,電話番号,都道府県,ブランド,緯度,経度,利用可否,備考
クリレス,レフボン コープさっぽろあいの里店,札幌市北区あいの里1-5 コープさっぽろあいの里店内,011-778-3801,北海道,レフボン,43.17…,141.40…,可,
```

- 先頭4列は **会社,店舗名,住所,電話番号**。住所は PDF の書き方のまま(都道府県は「都道府県」列)。
- **利用可否**: `可` / `不可`(注記で使えない) / `一部不可`(SA のフードコートなど一部だけ不可) / `条件付き`(ゴルフ場内レストラン)。理由は「備考」に。
- **緯度・経度** が空の店は、アプリが市区町村の中心のおおよその位置に「？」のピンで置きます。

手で作った CSV でも、この列のとおりなら `data/stores/` に置くだけでアプリに出ます(会社名は `companies.csv` にも1行足してください)。

---

## 🔒 公開できない会社(例: イオン、マクドナルド)

このアプリは公開リポジトリから Streamlit Community Cloud で公開する前提です。店舗一覧の転載が規約で禁じられている会社は、次のように扱います。

- `data/companies.csv` の **公開** を `不可` にし、**店舗一覧URL** には公式の店舗検索のページを書く(店舗 CSV はリポジトリに置かない)
- 公開アプリでその会社を選ぶと、ピンの代わりに「公式の店舗検索」へのリンクが出ます
- 作り直しのスクリプト(`scripts/build_stores.py`)も、公開 `不可` の会社は飛ばします

### 自分だけで見る
- マクドナルド: 手元で `python fetchers/mcdonalds.py`(東京都・神奈川県。`--prefs 13 14 12` のように都道府県コードで追加)を実行すると、公式の店舗検索から 1.5 秒おきに取って `data/private/マクドナルド.csv` を作ります(緯度経度つき、約 30 分)。店舗ページで「特殊立地店舗」のアイコンが付いた店は 利用可否=`要確認`
- 手元で動かすとき: 店舗 CSV(列は上と同じ)を `data/private/` に置く。`data/private/` は `.gitignore` 済みなので、コミットされません。置いた会社のピンが出ます(ポップアップに「手元のデータ」と出ます)
- 公開アプリで一時的に見たいとき: サイドバーの「CSV・PDF を追加で読み込む」から CSV を読み込む。その画面の中だけで使い、どこにも保存しません
- 公開アプリでいつも自分だけ見たいとき(**プライベートモード**): 非公開リポジトリに CSV を置き、アプリがトークンで読みます。左の欄のいちばん上の「🔒 プライベートモード」にパスワードを入れたときだけピンが出て、ほかの人にはリンクだけが見えます。入ったページをブックマークすると 30 日は入れ直さなくて済みます。手順は絵つきで [docs/private-mode.md](docs/private-mode.md) にあります。

#### 公開アプリで自分だけ見る設定(最初の1回)
1. GitHub で **非公開(Private)** のリポジトリを作る(例: `Shareholder_benefit_map-private`)。中に `stores/` フォルダを作り、店舗 CSV(列は上と同じ)を置く
2. GitHub の Settings → Developer settings → **Fine-grained tokens** でトークンを作る。Repository access は **そのリポジトリだけ**、Permissions は **Contents: Read-only** だけにする
3. Streamlit Community Cloud の Manage app → ⋮ → **Settings → Secrets** に、次の形で貼る(見本は `.streamlit/secrets.toml.example`)

```toml
[private_data]
repo = "w-index-m/Shareholder_benefit_map-private"
path = "stores"
token = "（2 で作ったトークン）"
password = "（自分で決めたパスワード）"
```

トークンとパスワードは画面やログに出しません。CSV を入れ替えたら、1 時間以内に反映されます(すぐ見たいときは Manage app → Reboot app)。

## 🔄 店舗一覧の作り直し・会社の追加

### 新しい会社を足す
1. `data/companies.csv` に1行足す(`会社,正式名称,店舗一覧URL` だけ書けば、残りは自動で入ります)
2. GitHub に push すると、Actions の **build-stores** が PDF を取ってきて `data/stores/<会社>.csv` を作り、緯度経度も入れてコミットします
   (手で動かすときは Actions タブ → build-stores → Run workflow。会社名を入れるとその会社だけ)

PDF の形が「店舗名 / 住所 / 電話番号 が列に並んだ表」ならそのまま読めます。形が違う会社は `pdf_parser.py` に読み方を足すか、上の列のとおりに CSV を手で作って置いてください。

### 新しい月の PDF にする
`data/companies.csv` の **店舗一覧URL** を新しい PDF の URL に書き換えて push するだけです。毎月 5 日にも自動で作り直します。前回との店舗の増減は Actions のログに出ます。

### 手元で作り直す
```bash
python scripts/build_stores.py                          # 全社(URL から取得・緯度経度も計算)
python scripts/build_stores.py --company クリレス
python scripts/build_stores.py --company クリレス --pdf pdfs/手元の.pdf   # 手元の PDF を使う
python scripts/build_stores.py --no-geocode             # 緯度経度は控えにある分だけ
```

- 読み取ったあと、PDF 上の電話番号の数と店舗数を比べ、合わなければ警告を出します。
- 緯度経度は **国土地理院の住所検索** → 見つからなければ **Nominatim(OpenStreetMap)** の順に、1 秒に 1 件ずつ問い合わせます。一度引いた住所は `data/geocode_cache.csv` に残るので、次からは問い合わせません。初回は 1,000 件で 20〜30 分ほどかかります。

---

## 🏗️ ファイル構成

```
├── app.py               Streamlit アプリ(地図・一覧)
├── store_data.py        CSV の列の決まりと読み込み
├── pdf_parser.py        店舗一覧 PDF の読み取り(列の位置で読む・注記の利用不可)
├── geocoder.py          住所の短縮と OpenStreetMap での検索(駅名探しにも使う)
├── area_coords.py       主な駅・市区町村の座標
├── scripts/
│   ├── build_stores.py  PDF → CSV の作り直し
│   └── geocode.py       住所 → 緯度経度(控えつき)
├── .github/workflows/build-stores.yml
├── data/                上の「データの形」
└── pdfs/                手元に置いた PDF(作り直しの予備)
```

---

## ⚠️ 出典と注意
- 店舗情報は各社が公開している「株主様ご優待券 ご利用店舗のご案内」PDF から作っています。出典の URL と基準日は `data/companies.csv` とアプリのサイドバーにあります。
- 店舗は月の途中でも開店・閉店・業態変更があります。お出かけ前に各社の最新の一覧でご確認ください。
- 緯度経度は住所から機械的に求めたもので、ずれることがあります。

## 📝 ライセンス
MIT License(コード)。店舗情報の権利は各社にあります。

## 🙏 使用ライブラリ・データ
- [Streamlit](https://streamlit.io/) / [streamlit-folium](https://github.com/randyzwitch/streamlit-folium) / [Folium](https://python-visualization.github.io/folium/)
- [pdfplumber](https://github.com/jsvine/pdfplumber)
- [国土地理院 住所検索](https://msearch.gsi.go.jp/) / [Nominatim / OpenStreetMap](https://nominatim.org/)

### 地図に載せていない会社の店を探す(OpenStreetMap・Google マップ)

駅名を入れるか地図をクリックすると、地図の下で、地図に載せていない会社(松屋・吉野家・マクドナルド・イオン・ゼンショーなど)の店を探せます。選ぶのは会社だけです(最初は全部選ばれています)。ブランドを外したり、ほかのお店の名前を足したりしたいときは「お店を細かく選ぶ」を開きます。

- **OpenStreetMap の店を地図に出す:** 「OpenStreetMap の店も上の地図に出す」をオンにすると、選んだ会社の店を OpenStreetMap(Overpass API)から探し、選んだ半径の中のものを黒いピンで上の地図に重ねます。会社ごとに何店見つかったかも出ます。各社のサイトから写したデータではありません。OpenStreetMap に登録されていない店は出ません。結果は30分だけ覚えておき、同じ場所で何度も問い合わせないようにしています。地図データ © OpenStreetMap contributors(ODbL)。
- **Google マップで探す:** 各社の主なお店の名前を4つずつ「松屋か吉野家かマクドナルド」のように「か」でつなぎ、ボタン1本で1つの検索にします(Google マップは「OR」でつなぐと最初の名前しか探さず、「か」でも5つ以上つなぐと一部しか出なかったため)。最初の3本だけを見せ、残りは折りたたみます。中心は駅(またはクリックした地点)で、拡大の度合いは選んだ半径に合わせます。出ない会社があるときは、その下の会社ごとのボタンを使ってください。お店ごとのボタンは「お店ごとに Google マップで探す」の中にあります。
- ブランドの一覧は `data/gmap_brands.csv`(会社,ブランド,…)です。会社ごとの最初の行が、その会社の主なお店です。店舗のデータはリポジトリに入れていません。
- `data/company_groups.csv`(会社,くくり)に同じくくりを書いた会社は、Google マップの同じボタンにまとめて探します(例: 持ち帰り・中食 = ロック・フィールドと柿安)。ボタンには「(持ち帰り・中食)」と出ます。

#### アプリの中に Google マップを出す鍵の作り方(Maps Embed API)

1. [Google Cloud コンソール](https://console.cloud.google.com/) でプロジェクトを作り、「API とサービス」→「ライブラリ」で **Maps Embed API** を有効にする(請求先アカウントの登録を求められます)
2. 「API とサービス」→「認証情報」→「認証情報を作成」→「API キー」で鍵を作る
3. 作った鍵の設定で、次の2つの制限をかける
   - **アプリケーションの制限:** 「ウェブサイト」を選び、`https://yuutai-map.streamlit.app/*` を足す
   - **API の制限:** 「キーを制限」を選び、**Maps Embed API** だけにする
4. Streamlit の Manage app → ⋮ → Settings → Secrets に、次を足して保存する

```toml
[google_maps]
embed_key = ""   # 作った鍵
```

鍵は地図を表示するときにブラウザに渡るので、上の2つの制限は必ずかけてください。費用は [Maps Embed API の使用量と請求額](https://developers.google.com/maps/documentation/embed/usage-and-billing?hl=ja) で確かめてください。
