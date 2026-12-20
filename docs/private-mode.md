# プライベートモードの設定(最初の1回だけ)

![プライベートモードのしくみ](images/private-mode-flow.svg)

パスワードを入れた人の画面にだけ、規約で地図に載せられない会社(イオン・松屋・吉野家・マクドナルドなど)の店もピンで出します。ほかの人には、今までどおり公式サイトへのリンクだけが見えます。

あなたの作業は次の 3 つです。どれも GitHub と Streamlit の画面のボタン操作だけです。

| | やること | かかる時間 |
|---|---|---|
| ① | 非公開リポジトリを作り、店舗の CSV を入れる | 5 分 |
| ② | 読むだけのトークンを作る | 3 分 |
| ③ | Streamlit の Secrets にトークンとパスワードを貼る | 2 分 |

---

## ① 非公開リポジトリを作り、CSV を入れる

1. GitHub の右上の **＋** → **New repository** を押す
2. **Repository name** に `Shareholder_benefit_map-private` と入れる
3. **Private** を選ぶ(ここが大事です)
4. **Add a README file** にチェックを入れて、**Create repository** を押す
5. 渡された `private-repo-package.zip` を、パソコンで展開する(中に `stores` フォルダがあります)
6. できたリポジトリの画面で **Add file** → **Upload files** を押し、`stores` フォルダをそのままドラッグする
7. 下の **Commit changes** を押す

> リポジトリの画面に `stores` フォルダが見え、中に `イオン.csv` などが並んでいれば完了です。

## ② 読むだけのトークンを作る

1. GitHub の右上の自分のアイコン → **Settings** を押す
2. 左の一番下の **Developer settings** → **Personal access tokens** → **Fine-grained tokens** を押す
3. **Generate new token** を押す
4. 次のように選ぶ
   - **Token name**: `yuutai-map` など、分かる名前
   - **Expiration**: 好きな期限(切れたら作り直して③を貼り直します)
   - **Repository access**: **Only select repositories** → `Shareholder_benefit_map-private` だけを選ぶ
   - **Permissions** → **Repository permissions** → **Contents** を **Read-only** にする(ほかは触らない)
5. **Generate token** を押し、出てきた `github_pat_…` をコピーする

> トークンはこの画面でしか見られません。閉じる前に③に貼ってください。人には送らないでください。

## ③ Streamlit の Secrets に貼る

1. <https://share.streamlit.io> を開き、`yuutai-map` の行の **⋮** → **Settings** を押す
2. **Secrets** を押し、次をそのまま貼る。`token` に②のトークン、`password` に入るときのパスワードを入れる

```toml
[private_data]
repo = "w-index-m/Shareholder_benefit_map-private"
path = "stores"
token = "github_pat_ここに②のトークン"
password = "ここに入るときのパスワード"
```

3. **Save changes** を押す(アプリが自動で再起動します)

---

## 使い方

1. アプリを開き、左の欄のいちばん上の **🔒 プライベートモード** にパスワードを入れて **入る** を押す(スマホは左上の **>** で欄が開きます)
2. 「🔓 プライベートモード中」と出て、イオン・松屋などのピンが増えます
3. **この端末で30日覚える** にチェックを入れたまま入ると、ページの URL に入った印が付きます。そのページをブックマークか「ホーム画面に追加」しておくと、30 日間はそこから開けば入れ直さなくて済みます
4. 終わるときは **ログアウト** を押します

### 気をつけること
- 入ったあとの URL には印が付いているので、人に送らないでください。送ってしまったときは、Secrets のパスワードを変えると、それまでの印は全部使えなくなります
- パスワードは Secrets を書き換えるだけで変えられます。`admin` のような短いものは当てられやすいので、気になったら長めの言葉にしてください
- CSV を入れ替えたら、1 時間以内に反映されます。すぐ見たいときは Manage app → **Reboot app**
- トークンとパスワードは、画面・ログ・エラー表示のどこにも出しません

### うまくいかないとき
| 出た表示 | 確かめること |
|---|---|
| トークンが違うか期限切れです | ②をやり直して、③の `token` を貼り直す |
| トークンにこのリポジトリを読む権限がありません | ②の Repository access と Contents: Read-only |
| リポジトリか path が見つかりません | ③の `repo` の名前と、①の `stores` フォルダ |
| 「🔒 プライベートモード」の欄が出ない | ③の `[private_data]` の 4 つ(repo・path・token・password)が全部入っているか |
