// 株主優待マップを「Claude → GitHub → Streamlit → ブラウザで確認」の流れで作った過程を図解するスライド(日本語・英語)。
//   npm i pptxgenjs   (jszip は pptxgenjs と一緒に入る)
//   node docs/slides/build_flow_deck.js ja docs/slides/claude-github-streamlit-flow.ja.pptx
//   node docs/slides/build_flow_deck.js en docs/slides/claude-github-streamlit-flow.en.pptx
// 見た目は syslog-analyzer の docs/slides/build_usage_guide_deck.js(今後の基準)にそろえた。
// 内容は README.md・PR #1〜#33 の説明・data/companies.csv・data/stores/*.csv(2026-12-20 時点)から。
// 画面の絵はイメージで、実際の画面の写しではない。
const pptxgen = require("pptxgenjs");
const LANG = process.argv[2] === "en" ? "en" : "ja";
const OUT = process.argv[3] || `claude-github-streamlit-flow.${LANG}.pptx`;
const t = (ja, en) => (LANG === "en" ? en : ja);

const C = {
  ink: "16202A", deep: "0E3B43", deep2: "12505A", paper: "FFFFFF", mist: "EEF4F4",
  amber: "F2A541", teal: "1F8A7E", red: "C8433F", blue: "2F6690", gray: "5F6B7A",
  line: "CFDCDC", mint: "D9F0EC", sand: "FCEBD2", rose: "F6DEDD", sky: "DBE8F3",
  brown: "8A5A12", slate: "3D5560", wine: "7A3330", sub: "4D5B66", pale: "C9DCDC", green: "3ECF8E",
  osm: "7EBC6F", gmap: "4285F4", gh: "24292F", st: "FF4B4B",
};
const F = t("メイリオ", "Calibri");
const pptx = new pptxgen();
pptx.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
pptx.title = t("株主優待マップができるまで", "How the Shareholder Benefit Map was built");
pptx.theme = { headFontFace: F, bodyFontFace: F };
const W = 13.333;
let page = 0;
const FOOT = t("株主優待マップ ・ Claude → GitHub → Streamlit → ブラウザ", "Shareholder Benefit Map ・ Claude → GitHub → Streamlit → Browser");

function base(title, opt = {}) {
  const s = pptx.addSlide();
  page++;
  s.background = { color: opt.dark ? C.deep : C.paper };
  if (title) {
    s.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: 0.12, fill: { color: C.amber }, line: { color: C.amber } });
    s.addText(title, { x: 0.6, y: 0.32, w: W - 1.2, h: 0.75, fontFace: F, fontSize: 28, bold: true, color: opt.dark ? C.paper : C.deep, margin: 0 });
  }
  if (opt.lead) s.addText(opt.lead, { x: 0.6, y: 1.05, w: W - 1.2, h: 0.5, fontFace: F, fontSize: 15, color: opt.dark ? C.pale : C.sub, margin: 0 });
  s.addText(FOOT, { x: 0.6, y: 7.05, w: 9, h: 0.3, fontFace: F, fontSize: 10, color: opt.dark ? "8FB3B6" : C.gray, margin: 0 });
  s.addText(String(page), { x: W - 1.1, y: 7.05, w: 0.5, h: 0.3, fontFace: F, fontSize: 10, color: opt.dark ? "8FB3B6" : C.gray, align: "right", margin: 0 });
  return s;
}
function box(s, x, y, w, h, fill, line) {
  s.addShape(pptx.ShapeType.roundRect, { x, y, w, h, rectRadius: 0.12, fill: { color: fill }, line: { color: line || fill, width: 1 } });
}
function txt(s, tx, x, y, w, h, o = {}) {
  s.addText(tx, Object.assign({ x, y, w, h, fontFace: F, fontSize: 14, color: C.ink, margin: 0.06, valign: "top" }, o));
}
function arrow(s, x1, y1, x2, y2, color, width) {
  // 幅・高さが負の図形は PowerPoint が読み込めないので、上向き・左向きは反転で表す
  s.addShape(pptx.ShapeType.line, {
    x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1),
    flipH: x2 < x1, flipV: y2 < y1,
    line: { color: color || C.amber, width: width || 3, endArrowType: "triangle" },
  });
}
function card(s, x, y, w, h, head, body, color, o = {}) {
  box(s, x, y, w, h, o.fill || C.paper, o.line || C.line);
  if (color) s.addShape(pptx.ShapeType.rect, { x: x + 0.02, y: y + 0.02, w: w - 0.04, h: 0.1, fill: { color }, line: { color } });
  txt(s, head, x + 0.15, y + 0.2, w - 0.3, 0.45, { fontSize: o.hs || 16, bold: true, color: o.hc || C.ink });
  txt(s, body, x + 0.15, y + 0.62, w - 0.3, h - 0.72, { fontSize: o.bs || 12.5, color: o.bc || C.sub });
}
function circleNum(s, n, x, y, color) {
  s.addShape(pptx.ShapeType.ellipse, { x, y, w: 0.42, h: 0.42, fill: { color: color || C.amber }, line: { color: color || C.amber } });
  txt(s, String(n), x, y, 0.42, 0.42, { fontSize: 15, bold: true, align: "center", valign: "middle", margin: 0, color: color ? C.paper : C.ink });
}
function windowPic(s, x, y, w, h, color) {
  box(s, x, y, w, h, C.paper, "9AAFB2");
  s.addShape(pptx.ShapeType.rect, { x: x + 0.02, y: y + 0.02, w: w - 0.04, h: 0.22, fill: { color: color || C.deep2 }, line: { color: color || C.deep2 } });
}
// スマホの絵: 地図・半径の円・ピン
function phonePic(s, x, y, w, h, opt = {}) {
  box(s, x, y, w, h, "1B2830", "1B2830");
  const ix = x + 0.12, iy = y + 0.35, iw = w - 0.24, ih = h - 0.6;
  s.addShape(pptx.ShapeType.rect, { x: ix, y: iy, w: iw, h: ih, fill: { color: "E7F0E2" }, line: { color: "E7F0E2" } });
  // 道(地図らしさ)
  s.addShape(pptx.ShapeType.rect, { x: ix, y: iy + ih * 0.38, w: iw, h: 0.06, fill: { color: "FFFFFF" }, line: { color: "FFFFFF", width: 0 } });
  s.addShape(pptx.ShapeType.rect, { x: ix + iw * 0.55, y: iy, w: 0.06, h: ih * 0.75, fill: { color: "FFFFFF" }, line: { color: "FFFFFF", width: 0 } });
  const cx = ix + iw * 0.5, cy = iy + ih * 0.42, r = Math.min(iw, ih) * 0.36;
  s.addShape(pptx.ShapeType.ellipse, { x: cx - r, y: cy - r, w: 2 * r, h: 2 * r, fill: { color: "2F6690", transparency: 85 }, line: { color: C.blue, width: 1.5 } });
  const pins = opt.pins || [[-0.5, -0.3, C.red], [0.3, -0.5, C.teal], [0.55, 0.2, C.amber], [-0.2, 0.45, C.blue], [-0.65, 0.15, C.wine], [0.1, 0.05, C.red]];
  pins.forEach(p => s.addShape(pptx.ShapeType.ellipse, { x: cx + p[0] * r - 0.06, y: cy + p[1] * r - 0.06, w: 0.12, h: 0.12, fill: { color: p[2] }, line: { color: "FFFFFF", width: 1 } }));
  txt(s, "★", cx - 0.12, cy - 0.15, 0.24, 0.3, { fontSize: 14, color: C.amber, align: "center", margin: 0, bold: true });
  if (opt.button) {
    box(s, ix + 0.08, iy + ih - 0.42, iw - 0.16, 0.34, C.gmap);
    txt(s, opt.button, ix + 0.08, iy + ih - 0.42, iw - 0.16, 0.34, { fontSize: 8.5, bold: true, color: C.paper, align: "center", valign: "middle", margin: 0 });
  }
}
// ロゴ風の丸いアイコン(文字だけ)
function badge(s, x, y, d, color, label, fs) {
  s.addShape(pptx.ShapeType.ellipse, { x, y, w: d, h: d, fill: { color }, line: { color } });
  txt(s, label, x, y, d, d, { fontSize: fs || 14, bold: true, color: C.paper, align: "center", valign: "middle", margin: 0 });
}

// 1. 表紙
{
  const s = base(null, { dark: true });
  txt(s, t("株主優待マップが\nできるまで", "How the\nShareholder\nBenefit Map\nwas built"), 0.7, 1.0, 6.4, t(2.2, 3.0), { fontSize: t(44, 40), bold: true, color: C.paper });
  txt(s, t("スマホで頼んで、AI が作り、GitHub に残し、\nStreamlit で公開して、ブラウザで確かめる",
    "Ask from a phone, let AI build it, keep it on GitHub,\npublish with Streamlit, check it in the browser"), 0.7, t(3.4, 4.1), 6.4, 1.0, { fontSize: 17, color: C.pale });
  txt(s, t("yuutai-map.streamlit.app ・ 2026年12月20日\nPR #1〜#33 の記録をもとに、絵を先にまとめました",
    "yuutai-map.streamlit.app ・ December 20, 2026\nBased on pull requests #1–#33, pictures first"), 0.7, t(4.7, 5.3), 6.4, 0.9, { fontSize: 13, color: "8FB3B6" });
  const chain = [
    [C.amber, "Claude", t("作る", "builds")],
    [C.gh, "GitHub", t("残す", "keeps")],
    [C.st, "Streamlit", t("公開する", "publishes")],
    [C.blue, t("ブラウザ", "Browser"), t("確かめる", "checks")],
  ];
  chain.forEach((c, i) => {
    const y = 0.9 + i * 1.45;
    box(s, 8.6, y, 3.6, 1.05, c[0]);
    txt(s, c[1], 8.75, y + 0.1, 2.3, 0.5, { fontSize: 20, bold: true, color: c[0] === C.amber ? C.ink : C.paper });
    txt(s, c[2], 8.75, y + 0.55, 3.3, 0.4, { fontSize: 13, color: c[0] === C.amber ? C.ink : "F2F2F2" });
    if (i < 3) arrow(s, 10.4, y + 1.08, 10.4, y + 1.42, C.pale);
  });
  arrow(s, 12.3, 0.9 + 3 * 1.45 + 0.5, 12.3, 1.4, C.amber, 2.5);
  txt(s, t("直す", "fix"), 12.35, 3.0, 0.8, 0.4, { fontSize: 12, color: C.amber, bold: true });
}

// 2. できたもの
{
  const s = base(t("できたもの:優待が使える店を地図で探すアプリ", "What we built: a map of stores that accept shareholder perks"),
    { lead: t("駅名を入れるか地図をクリックすると、そこから 1〜20km の円と、円の中の店を近い順に出します。",
      "Type a station name or tap the map; it draws a 1–20 km circle and lists the stores inside, nearest first.") });
  phonePic(s, 0.8, 1.75, 2.8, 5.05, { button: t("🔎 駅を中心に Google マップで探す", "🔎 Search Google Maps here") });
  const nums = [
    [C.teal, "10" + t("社", ""), t("5,465店", "companies"), t("地図にピンで出す会社と店", "5,465 stores shown as pins on the map")],
    [C.blue, "20" + t("社", ""), t("リンク", "companies"), t("規約で転載できない会社は公式の店舗検索と Google マップへ", "terms forbid copying, so they get links to official search and Google Maps")],
    [C.amber, "33", "PR", t("31件をマージ、1件は規約で見送り、1件は確認待ち", "31 merged, 1 dropped over terms, 1 waiting")],
    [C.red, t("約9", "~9"), t("時間", "hours"), t("最初の PR(2:15)から #33 のマージ(11:31)まで", "from PR #1 (2:15) to merging #33 (11:31, JST)")],
  ];
  nums.forEach((n, i) => {
    const x = 4.0 + (i % 2) * 4.45, y = 1.75 + Math.floor(i / 2) * 2.55;
    box(s, x, y, 4.25, 2.35, C.mist, C.line);
    s.addShape(pptx.ShapeType.rect, { x: x + 0.02, y: y + 0.02, w: 4.21, h: 0.1, fill: { color: n[0] }, line: { color: n[0] } });
    txt(s, [{ text: n[1], options: { fontSize: 44, bold: true, color: n[0] } }, { text: "  " + n[2], options: { fontSize: 22, bold: true, color: C.deep } }], x + 0.2, y + 0.25, 3.9, 0.95, { valign: "bottom" });
    txt(s, n[3], x + 0.2, y + 1.3, 3.9, 0.95, { fontSize: 14, color: C.sub });
  });
}

// 3. 全体の流れ(ループ)
{
  const s = base(t("全体の流れ:頼む → 作る → 残す → 公開 → 確かめる → また頼む", "The loop: ask → build → keep → publish → check → ask again"),
    { lead: t("この6つを1日で何十回も回しました。人がするのは「頼む」「マージと言う」「見て指摘する」の3つだけ。",
      "We went around this loop dozens of times in one day. The person only asks, says “merge”, and looks.") });
  const st = [
    [C.blue, "📱", t("スマホで頼む", "Ask from a phone"), t("「○○の店も入れて」\n「ボタンは1つでいい」", "“Add company X”\n“One button is enough”")],
    [C.amber, "🤖", t("Claude が作る", "Claude builds"), t("会社ごとに作業を分けて\n店舗一覧・コードを作る", "One task per company:\nstore lists and code")],
    [C.gh, "🐙", t("GitHub に PR", "Pull request on GitHub"), t("変更をまとめて\n「Before / After」で説明", "Changes bundled and\nexplained as Before/After")],
    [C.teal, "✅", t("「#N をマージ」", "“Merge #N”"), t("人がひと言で決める\n(AI は勝手にマージしない)", "The person decides in one line\n(AI never merges on its own)")],
    [C.st, "🚀", t("Streamlit が公開", "Streamlit deploys"), t("main が変わると\n数分で自動で入れ替わる", "When main changes it\nredeploys in minutes")],
    [C.red, "👀", t("Safari で確かめる", "Check in Safari"), t("スクリーンショットを\n送って「ここが変」", "Send a screenshot:\n“this looks wrong”")],
  ];
  // 円形に並べる(左上から時計回り)
  const pos = [[0.7, 1.75], [4.75, 1.75], [8.8, 1.75], [8.8, 4.55], [4.75, 4.55], [0.7, 4.55]];
  st.forEach((v, i) => {
    const [x, y] = pos[i];
    box(s, x, y, 3.8, 2.1, C.paper, v[0]);
    s.addShape(pptx.ShapeType.rect, { x: x + 0.02, y: y + 0.02, w: 3.76, h: 0.1, fill: { color: v[0] }, line: { color: v[0] } });
    circleNum(s, i + 1, x + 0.15, y + 0.28, v[0]);
    txt(s, v[1] + " " + v[2], x + 0.65, y + 0.25, 3.1, 0.5, { fontSize: 17, bold: true });
    txt(s, v[3], x + 0.2, y + 0.85, 3.5, 1.15, { fontSize: 14.5, color: C.sub });
  });
  arrow(s, 4.55, 2.8, 4.73, 2.8); arrow(s, 8.6, 2.8, 8.78, 2.8);
  arrow(s, 10.7, 3.88, 10.7, 4.53);
  arrow(s, 8.78, 5.6, 8.6, 5.6); arrow(s, 4.73, 5.6, 4.55, 5.6);
  arrow(s, 2.6, 4.53, 2.6, 3.88, C.red);
}

// 4. 役割分担
{
  const s = base(t("だれが何をしたか", "Who did what"),
    { lead: t("人は「決める」と「見る」。手を動かすのは AI と自動の仕組み。", "The person decides and looks. AI and automation do the hands-on work.") });
  const r = [
    [C.blue, t("👤 あなた(スマホ)", "👤 You (phone)"), t("何を作るか決める\n「#N をマージ」と言う\n公開された画面を見て指摘する\n作業用ブランチを消す", "Decide what to build\nSay “merge #N”\nLook at the live app and point out issues\nDelete leftover work branches")],
    [C.amber, "🤖 Claude", t("会社ごとに作業を分けて同時に進める\n規約を読んで公開してよいか判断\nCSV・コード・説明を書いて PR\nテストで画面が落ちないか確かめる", "Run one task per company in parallel\nRead site terms and decide if data can be public\nWrite CSV, code and the PR text\nTest that the app does not crash")],
    [C.gh, "🐙 GitHub", t("コードと店舗データを残す\nPR で変更を見比べる\nActions が店舗サイトから取得\n毎月自動で作り直す", "Keep code and store data\nCompare changes in pull requests\nActions fetch from store websites\nRebuild data every month")],
    [C.st, "🚀 Streamlit", t("main ブランチから自動で公開\nサーバーの準備はいらない\n秘密の値は Secrets に入れる", "Publish automatically from main\nNo server to set up\nSecrets hold private values")],
  ];
  r.forEach((v, i) => card(s, 0.6 + i * 3.07, 1.75, 2.9, 3.55, v[1], v[2].split("\n").map(l => t("・", "• ") + l).join("\n"), v[0], { bs: 14, hs: 17 }));
  box(s, 0.6, 5.5, 12.15, 1.3, C.sand, C.amber);
  txt(s, t("✋ AI が勝手にしないこと", "✋ What the AI does not do on its own"), 0.8, 5.58, 11.8, 0.4, { fontSize: 15, bold: true, color: C.brown });
  txt(s, t("マージ・ブランチの削除・鍵や Secrets の設定・規約が読めず判断できない会社(しまむら など)は、いつも人に聞いてから。",
    "Merging, deleting branches, setting keys or Secrets, and companies whose terms could not be read (e.g. Shimamura) always wait for the person."), 0.8, 6.0, 11.8, 0.75, { fontSize: 14, color: C.ink });
}

// 5. 店舗データの集め方
{
  const s = base(t("店舗データの集め方:届かないサイトは Actions で取る", "Store data: GitHub Actions fetches what the sandbox can't reach"),
    { lead: t("Claude の作業環境からは多くの会社のサイトが 403 で開けなかったため、GitHub Actions に取りに行かせました。",
      "Most company sites returned 403 to Claude's sandbox, so GitHub Actions fetched them instead.") });
  const steps = [
    [C.amber, t("① 調べる", "1. Research"), t("優待ページ・店舗検索の作りと規約を読む", "Read the perk page, store search and terms")],
    [C.gh, t("② Actions で取る", "2. Fetch in Actions"), t("作業用ブランチに push するとワークフローが店舗を取得", "Push to a work branch; the workflow downloads stores")],
    [C.slate, t("③ 暗号化して渡す", "3. Encrypt it"), t("結果を公開鍵で暗号化してブランチに置く(鍵を持つ側だけが読める)", "Encrypt the result with a public key; only the key holder can read it")],
    [C.amber, t("④ CSV にする", "4. Make the CSV"), t("手元で開いて形をそろえ、緯度経度・使える/使えないを付ける", "Decrypt locally, tidy it, add lat/lon and usable / not usable")],
    [C.teal, t("⑤ PR にする", "5. Open a PR"), t("公開してよい会社は CSV、だめな会社は1行だけ", "Public companies: the CSV. Others: one line only")],
  ];
  steps.forEach((v, i) => {
    const x = 0.6 + i * 2.5;
    box(s, x, 1.85, 2.25, 2.4, C.mist, v[0]);
    s.addShape(pptx.ShapeType.rect, { x: x + 0.02, y: 1.87, w: 2.21, h: 0.1, fill: { color: v[0] }, line: { color: v[0] } });
    txt(s, v[1], x + 0.1, 2.05, 2.05, 0.5, { fontSize: 15, bold: true });
    txt(s, v[2], x + 0.1, 2.6, 2.05, 1.6, { fontSize: 13, color: C.sub });
    if (i < 4) arrow(s, x + 2.27, 3.05, x + 2.48, 3.05);
  });
  card(s, 0.6, 4.55, 3.95, 2.25, t("📍 緯度経度", "📍 Latitude / longitude"), t("公式の店舗検索に座標があればそれを使う。無ければ住所から国土地理院 → OpenStreetMap(Nominatim)の順に1秒1件で引く。",
    "Use official coordinates when the store search has them; otherwise geocode the address with GSI (Japan) then OpenStreetMap Nominatim, one per second."), C.osm, { bs: 14 });
  card(s, 4.7, 4.55, 3.95, 2.25, t("🔢 数を合わせる", "🔢 Check the counts"), t("PDF の電話番号の数と店数を比べ、合わなければ警告。前回との増減もログに出す。",
    "Compare the number of phone numbers in the PDF with the store count and warn on mismatch; log the change since last time."), C.blue, { bs: 14 });
  card(s, 8.8, 4.55, 3.95, 2.25, t("🔄 毎月作り直す", "🔄 Rebuilt monthly"), t("Actions が毎月 公式の一覧を取り直してコミット。会社を足すときは companies.csv に1行足して push するだけ。",
    "Actions re-download official lists every month and commit. Adding a company = one line in companies.csv."), C.gh, { bs: 14 });
}

// 6. 規約の扱い
{
  const s = base(t("規約を読んで、公開するかを会社ごとに決めた", "We read each site's terms and decided per company"),
    { lead: t("公開リポジトリから公開するアプリなので、店舗一覧の転載が禁じられている会社は CSV を置かず、リンクだけにしました。",
      "The app is published from a public repo, so companies whose terms forbid copying store lists get no CSV — only links.") });
  box(s, 0.6, 1.85, 3.2, 1.3, C.amber);
  txt(s, t("会社のサイトの\n規約を読む", "Read the company's\nsite terms"), 0.6, 1.95, 3.2, 1.1, { fontSize: 17, bold: true, align: "center", valign: "middle" });
  box(s, 4.3, 1.85, 3.4, 1.3, C.paper, C.deep);
  txt(s, t("「私的使用を超える\n複製・転載を禁止」?", "“No copying beyond\nprivate use”?"), 4.3, 1.95, 3.4, 1.1, { fontSize: 16, bold: true, align: "center", valign: "middle", color: C.deep });
  arrow(s, 3.85, 2.5, 4.28, 2.5);
  // 書いていない → 公開
  arrow(s, 7.75, 2.2, 8.6, 2.2, C.teal);
  txt(s, t("なし", "No"), 7.9, 1.75, 0.6, 0.4, { fontSize: 11, color: C.teal, bold: true });
  box(s, 8.65, 1.6, 4.1, 1.05, C.mint, C.teal);
  txt(s, t("CSV を公開 → 地図にピン", "Publish the CSV → pins on the map"), 8.8, 1.7, 3.9, 0.9, { fontSize: 15, bold: true, color: C.deep, valign: "middle" });
  // 禁止 → リンクだけ
  arrow(s, 7.75, 2.85, 8.6, 3.35, C.red);
  txt(s, t("あり", "Yes"), 7.85, 3.1, 0.6, 0.4, { fontSize: 11, color: C.red, bold: true });
  box(s, 8.65, 2.95, 4.1, 1.05, C.rose, C.red);
  txt(s, t("CSV は非公開 → 公式検索と Google マップへのリンク", "Keep the CSV private → links to official search and Google Maps"), 8.8, 3.0, 3.9, 0.95, { fontSize: 13.5, bold: true, color: C.wine, valign: "middle" });
  card(s, 0.6, 4.3, 6.0, 2.5, t("📍 ピンで出す 10社(5,465店)", "📍 Pins: 10 companies (5,465 stores)"),
    t("クリレス 971 ・ トリドール 1,231 ・ すかいらーく 904(東京・神奈川)・ サンマルク 851 ・ ジョイフル 616 ・ 大庄 272 ・ ヴィア 263 ・ WDI 149 ・ きちり 123 ・ あさくま 85",
      "Create Restaurants 971 ・ Toridoll 1,231 ・ Skylark 904 (Tokyo & Kanagawa) ・ Saint Marc 851 ・ Joyfull 616 ・ Daisyo 272 ・ Via 263 ・ WDI 149 ・ Kichiri 123 ・ Asakuma 85"), C.teal, { bs: 15 });
  card(s, 6.75, 4.3, 6.0, 2.5, t("🔗 リンクだけ 20社", "🔗 Links only: 20 companies"),
    t("イオン・マクドナルド・吉野家・コロワイド・松屋・ゼンショー・ハニーズ・コメダ・大戸屋・アークランズ・ビックカメラ・ダスキン・ドトール・東和フード・ルノアール・ユナイテッド&コレクティブ・ヨシックス・ツルハ・ひらまつ・ワタミ",
      "AEON, McDonald's, Yoshinoya, Colowide, Matsuya, Zensho, Honeys, Komeda, Ootoya, Arcland, Bic Camera, Duskin, Doutor, Towa Food Service, Renoir, United & Collective, Yossix, Tsuruha, Hiramatsu, Watami"), C.red, { bs: 14.5 });
}

// 7. リンクだけの会社でも探せるように
{
  const s = base(t("リンクだけの会社でも、近くの店を探せるようにした", "Finding nearby stores even for link-only companies"),
    { lead: t("店のデータを持たずに済む3つの方法を用意しました。", "Three ways that work without storing those companies' data.") });
  windowPic(s, 0.6, 1.8, 3.85, 2.3, C.blue);
  [[t("会社", "Company"), t("リンク", "Link")], [t("松屋", "Matsuya"), t("駅の近く", "near station")], [t("イオン", "AEON"), t("駅の近く", "near station")], [t("ダスキン", "Duskin"), t("神奈川県", "prefecture")], [t("コメダ", "Komeda"), t("全国", "nationwide")]].forEach((r, i) => {
    txt(s, r[0], 0.8, 2.15 + i * 0.36, 1.6, 0.34, { fontSize: 11, bold: i === 0 });
    txt(s, r[1], 2.5, 2.15 + i * 0.36, 1.8, 0.34, { fontSize: 11, color: i === 0 ? C.ink : C.blue, bold: i === 0 });
  });
  phonePic(s, 5.33, 1.8, 2.4, 2.3, { pins: [], button: t("🔎 Google マップで探す", "🔎 Search Google Maps") });
  windowPic(s, 8.6, 1.8, 3.85, 2.3, C.slate);
  box(s, 9.38, 2.5, 2.3, 0.4, C.paper, "9AAFB2");
  txt(s, "🔑 ••••••", 9.43, 2.52, 2.2, 0.36, { fontSize: 12 });
  txt(s, t("パスワードが合えばピン", "Correct password → pins"), 8.7, 3.1, 3.65, 0.5, { fontSize: 12, align: "center", color: C.sub });
  const cols = [
    [C.blue, t("① 公式検索のリンク表 #26", "1. Store-search links #26"), t("地図の下に会社ごとの表。駅を決めたら「その近く」→「都道府県」→「全国」の順に、使えるいちばん細かいリンクを出す。",
      "A table under the map. Once a station is set, each company gets the most specific link that works: near the station → prefecture → nationwide.")],
    [C.gmap, t("② Google マップ #27〜30", "2. Google Maps #27–30"), t("会社を選ぶと、そのブランドをまとめて「松屋 OR 吉野家 …」で検索。中心は駅、拡大は選んだ半径に合わせる。",
      "Pick companies; their brands are searched together as “Matsuya OR Yoshinoya …”, centred on the station and zoomed to the chosen radius.")],
    [C.slate, t("③ 自分だけ見る #13", "3. Private view #13"), t("非公開リポジトリの CSV を読み取り専用トークンで読む。サイドバーにパスワードを入れたときだけピンが出る。",
      "Read CSVs from a private repo with a read-only token. Pins appear only after typing the password in the sidebar.")],
  ];
  cols.forEach((v, i) => card(s, 0.6 + i * 4.0, 4.35, 3.85, 2.45, v[1], v[2], v[0], { bs: 13.5, hs: 16 }));
}

// 8. OpenStreetMap との連携
{
  const s = base(t("OpenStreetMap との連携", "Working with OpenStreetMap"),
    { lead: t("地図そのもの・住所の位置・駅の位置の3か所で、無料の OpenStreetMap を使っています(鍵はいらない)。",
      "Free OpenStreetMap is used in three places — the map itself, address positions and station positions. No API key needed.") });
  badge(s, 5.65, 1.75, 2.0, C.osm, "OpenStreetMap", 15);
  const items = [
    [0.6, 1.8, t("🗺️ 地図の絵(タイル)", "🗺️ Map tiles"), t("folium(Leaflet)で OpenStreetMap の地図を出し、会社ごとの色のピンを置く。密集した所はまとめ、拡大すると分かれる。",
      "folium (Leaflet) draws OpenStreetMap tiles and puts company-coloured pins on top. Dense areas cluster and split when you zoom in.")],
    [8.45, 1.8, t("📍 住所 → 緯度経度", "📍 Address → coordinates"), t("国土地理院の住所検索で見つからない住所は Nominatim(OpenStreetMap の検索)で引く。一度引いた住所は控えに残す。",
      "Addresses the GSI geocoder cannot find are looked up with Nominatim (OpenStreetMap search). Results are cached.")],
  ];
  items.forEach(v => card(s, v[0], v[1], 4.3, 2.1, v[2], v[3], C.osm, { bs: 13.5 }));
  arrow(s, 4.95, 2.85, 5.6, 2.75, C.osm); arrow(s, 8.4, 2.85, 7.7, 2.75, C.osm);
  // 駅の位置の点検(#31)
  box(s, 0.6, 4.15, 12.15, 2.7, C.mist, C.line);
  txt(s, t("🚉 駅の位置を点検(PR #31)", "🚉 Checking station positions (PR #31)"), 0.8, 4.25, 6, 0.45, { fontSize: 17, bold: true, color: C.deep });
  txt(s, t("スマホで「矢向」の円の中心(★)が駅からずれているのに気づいたのがきっかけ。手書きだった103駅を OpenStreetMap の駅の位置と比べました。",
    "It started when the owner noticed on the phone that the ★ for Yako station was off. We compared all 103 hand-typed stations with OpenStreetMap."), 0.8, 4.7, 7.0, 1.0, { fontSize: 13, color: C.sub });
  [[C.blue, "103", t("駅を点検", "checked")], [C.teal, "42", t("駅が見つかった", "found in OSM")], [C.red, "18", t("駅が500m以上ずれ", "off by 500 m+")]].forEach((n, i) => {
    txt(s, n[1], 0.8 + i * 2.35, 5.75, 1.2, 0.7, { fontSize: 32, bold: true, color: n[0] });
    txt(s, n[2], 0.8 + i * 2.35, 6.4, 2.2, 0.4, { fontSize: 12, color: C.sub });
  });
  // ずれの絵
  s.addShape(pptx.ShapeType.rect, { x: 8.1, y: 4.35, w: 4.45, h: 2.35, fill: { color: "E7F0E2" }, line: { color: C.line } });
  s.addShape(pptx.ShapeType.rect, { x: 8.1, y: 5.3, w: 4.45, h: 0.08, fill: { color: "FFFFFF" }, line: { color: "FFFFFF", width: 0 } });
  txt(s, "★", 8.5, 5.75, 0.4, 0.4, { fontSize: 20, color: C.red, bold: true, margin: 0 });
  txt(s, t("前の位置", "old"), 8.4, 6.15, 1.2, 0.35, { fontSize: 11, color: C.red });
  box(s, 11.2, 4.85, 0.9, 0.32, C.slate);
  txt(s, t("矢向駅", "Yako Stn"), 11.2, 4.85, 0.9, 0.32, { fontSize: 10, color: C.paper, align: "center", valign: "middle", margin: 0 });
  txt(s, "★", 11.45, 5.2, 0.4, 0.4, { fontSize: 20, color: C.teal, bold: true, margin: 0 });
  arrow(s, 8.95, 5.85, 11.4, 5.45, C.amber, 2.5);
  txt(s, t("約2.3km", "~2.3 km"), 9.6, 5.85, 1.5, 0.35, { fontSize: 13, bold: true, color: C.brown });
}

// 9. Google マップとの連携
{
  const s = base(t("Google マップとの連携", "Working with Google Maps"),
    { lead: t("Google マップには店のデータを渡さず「駅名+店名」の検索語だけ。ボタンはスマホで見ながら4回変えました。",
      "Only a search phrase (“station + brand”) goes to Google Maps, never store data. The button changed 4 times.") });
  const ev = [
    ["#27", t("別々のボタン", "One button per brand"), t("「矢向駅の松屋」「矢向駅の吉野家」…と店ごとに押す", "“Matsuya near Yako”, “Yoshinoya near Yako”… one by one")],
    ["#28", t("まとめて探す", "Search together"), t("「松屋 OR 吉野家 OR …」で一気に。5店ごとに分けた", "“Matsuya OR Yoshinoya OR …” at once, split every 5 brands")],
    ["#29", t("会社で全部選ぶ", "Pick a company = all brands"), t("松屋を選ぶと松のや・すし松なども全部選ぶ", "Choosing Matsuya also selects Matsunoya, Sushimatsu, …")],
    ["#30", t("ボタン1つ", "Just one button"), t("会社を選んですぐ下のボタン1つ。中心は駅、拡大は半径に合わせる", "Pick companies, one button right below; centred on the station, zoom matches the radius")],
  ];
  ev.forEach((v, i) => {
    const x = 0.6 + i * 3.07;
    box(s, x, 1.85, 2.9, 2.55, i === 3 ? C.sky : C.mist, i === 3 ? C.gmap : C.line);
    badge(s, x + 0.15, 2.0, 0.75, C.gmap, v[0], 13);
    txt(s, v[1], x + 1.0, 2.1, 1.85, 0.6, { fontSize: 15, bold: true });
    txt(s, v[2], x + 0.15, 2.85, 2.6, 1.5, { fontSize: 14, color: C.sub });
    if (i < 3) arrow(s, x + 2.92, 3.1, x + 3.05, 3.1, C.gmap);
  });
  card(s, 0.6, 4.65, 4.0, 2.15, t("📌 ピンから開く", "📌 Open from a pin"), t("地図のピンを押すと「Googleマップで開く」。行き方や営業時間は Google マップで見る。",
    "Every pin has “Open in Google Maps” for directions and opening hours."), C.gmap, { bs: 14 });
  card(s, 4.7, 4.65, 4.0, 2.15, t("🧭 URL の形", "🧭 URL format"), t("/maps/search/検索語/@緯度,経度,ズームz\n半径 3km → ズーム13、1km → 14(アプリの地図と同じ計算)",
    "/maps/search/<query>/@lat,lon,<zoom>z\n3 km radius → zoom 13, 1 km → 14 (same maths as the app map)"), C.gmap, { bs: 13.5 });
  card(s, 8.8, 4.65, 3.95, 2.15, t("🔑 埋め込みの用意", "🔑 Ready to embed"), t("Maps Embed API の鍵を Streamlit の Secrets に入れると、Google マップがアプリの中にタブで出る。今は鍵なし=別タブで開く。",
    "Put a Maps Embed API key in Streamlit Secrets and Google Maps appears inside the app as tabs. Today there is no key, so it opens in a new tab."), C.slate, { bs: 13 });
}

// 10. スマホで確かめて直した例
{
  const s = base(t("スマホで見て、ひと言で直した例", "Seen on the phone, fixed from one message"),
    { lead: t("公開アプリを Safari で開き、スクリーンショットと一緒に気づいたことを送る。それが次の PR になりました。",
      "Open the live app in Safari, send a screenshot with what you noticed — that became the next pull request.") });
  const ex = [
    [t("「地図が前の場所のままになる」", "“The map stays on the old place”"), "#7", t("場所が決まると地図がそこへ移り、半径の円が収まる大きさに拡大", "The map now moves to the place and zooms so the circle fits")],
    [t("「松屋を選んだら全ブランドを選んで」", "“Choosing Matsuya should pick all its brands”"), "#29", t("会社を選ぶと、その会社のお店が最初から全部選ばれる", "Choosing a company now selects all of its brands")],
    [t("「ここはボタン1つでいい」", "“One button is enough here”"), "#30", t("ブランドのチップを折りたたみ、会社の選択のすぐ下にボタン1つ", "Brand chips folded away; one button right under the company picker")],
    [t("「矢向駅を中心に測っていない気がする」", "“It doesn't seem centred on Yako station”"), "#31", t("駅の位置を OpenStreetMap で点検し、18駅を直した(確認待ち)", "Stations checked against OpenStreetMap, 18 fixed (awaiting merge)")],
    [t("「読み込みが結構かかる」", "“Loading takes a while”"), t("作業中", "WIP"), t("入力欄と地図を先に出し、重い部分をあとから出す形に", "Show inputs and the map first, heavy parts afterwards")],
  ];
  ex.forEach((v, i) => {
    const y = 1.8 + i * 1.02;
    box(s, 0.6, y, 4.9, 0.85, C.sky, C.sky);
    txt(s, "💬 " + v[0], 0.75, y + 0.05, 4.7, 0.75, { fontSize: 13.5, bold: true, color: C.deep, valign: "middle" });
    arrow(s, 5.55, y + 0.42, 6.25, y + 0.42);
    badge(s, 6.35, y + 0.08, 0.7, v[1] === t("作業中", "WIP") ? C.gray : C.teal, v[1], 11);
    txt(s, v[2], 7.2, y + 0.05, 5.55, 0.75, { fontSize: 14, color: C.sub, valign: "middle" });
  });
}

// 11. 年表
{
  const s = base(t("年表:12月20日 未明〜昼", "Timeline: December 20, early morning to noon (JST)"),
    { lead: t("時刻は日本時間。PR を作った時刻で並べています。", "Times are JST, ordered by when each PR was opened.") });
  const y0 = 3.55;
  s.addShape(pptx.ShapeType.rect, { x: 0.6, y: y0, w: 12.15, h: 0.08, fill: { color: C.deep }, line: { color: C.deep } });
  const ph = [
    [0.6, "2:15", t("土台", "Foundation"), "#1, #3, #7", t("会社ごとの CSV と地図のピン、規約で公開できない会社の扱い、地図の移動", "Per-company CSV and map pins, rules for companies that cannot be public, map follows the place"), C.blue],
    [3.05, "2:32", t("会社を増やす", "Add companies"), "#2, #5–#25, #33", t("トリドール・ヴィア・サンマルク・あさくま・ジョイフル・大庄・WDI・きちり、リンクだけの会社も", "Toridoll, Via, Saint Marc, Asakuma, Joyfull, Daisyo, WDI, Kichiri and link-only ones"), C.amber],
    [5.5, "3:19", t("自分だけ見る", "Private view"), "#13", t("パスワードを入れたときだけ非公開の CSV のピン", "Pins from private CSVs only with the password"), C.slate],
    [7.95, "9:52", t("地図の下で探す", "Search links"), "#26–#30, #32", t("公式検索の表と Google マップのボタン", "Official-search table and the Google Maps button"), C.gmap],
    [10.4, "11:14", t("駅の位置", "Stations"), "#31", t("OpenStreetMap で駅を点検(確認待ち)", "Stations checked with OpenStreetMap (waiting)"), C.osm],
  ];
  ph.forEach((p, i) => {
    const x = p[0];
    s.addShape(pptx.ShapeType.ellipse, { x: x + 0.05, y: y0 - 0.16, w: 0.4, h: 0.4, fill: { color: p[5] }, line: { color: C.paper, width: 2 } });
    const up = i % 2 === 0;
    const by = up ? 1.75 : 4.1;
    box(s, x, by, 2.35, 1.65, C.paper, p[5]);
    txt(s, p[1] + "  " + p[2], x + 0.1, by + 0.08, 2.2, 0.45, { fontSize: 14, bold: true, color: C.deep });
    txt(s, p[3], x + 0.1, by + 0.48, 2.2, 0.35, { fontSize: 12, bold: true, color: p[5] });
    txt(s, p[4], x + 0.1, by + 0.8, 2.2, 0.85, { fontSize: 11.5, color: C.sub });
  });
  box(s, 0.6, 6.05, 12.15, 0.75, C.mist, C.line);
  txt(s, t("11:31 に #33(きちり 123店、ひらまつ・ワタミはリンク)をマージして、ピン 10社・リンク 20社に。ロック・フィールド・柿安・ハイデイ日高の追加も別の作業で進行中。",
    "Merging #33 at 11:31 (Kichiri 123 stores; Hiramatsu and Watami as links) brought it to 10 pin companies and 20 link-only ones. Rock Field, Kakiyasu and Hiday Hidaka are being added in parallel."), 0.75, 6.1, 11.9, 0.65, { fontSize: 12.5, color: C.sub, valign: "middle" });
}

// 12. うまくいかなかったこと
{
  const s = base(t("うまくいかなかったこと・気をつけたこと", "What went wrong, and what we watched out for"),
    { lead: t("速く作るほど起きやすいことを、そのつど直して仕組みに戻しました。", "Moving fast makes these easy to hit; each one was fixed and turned into a rule.") });
  const p = [
    [C.red, t("🚨 公開ログに店舗が一瞬出た", "🚨 Store rows leaked into a public log"), t("Actions の公開ログに、転載できない会社の8店の名前・住所が出た → ログをすぐ削除。以後ログには件数だけ出す。",
      "A public Actions log printed 8 stores of a company that forbids copying → deleted the log at once; logs now print counts only.")],
    [C.amber, t("🌿 作業用ブランチがたまる", "🌿 Work branches pile up"), t("作業環境からはブランチを消せない(403)。中身を空にして残し、約60本の削除をお願いすることに。",
      "The sandbox cannot delete branches (403). They were emptied, and the owner was asked to delete about 60.")],
    [C.osm, t("📍 駅の位置のずれ", "📍 Station positions were off"), t("手書きの駅の座標を確かめていなかった。スマホで気づいて OpenStreetMap で点検(#31)。見つからない61駅は「おおよその値」と表示。",
      "Hand-typed station coordinates had not been verified. Spotted on the phone and checked with OpenStreetMap (#31); 61 unmatched stations are labelled “approximate”.")],
    [C.blue, t("🚫 規約に合わない PR を見送り", "🚫 A PR dropped over terms"), t("マクドナルドの店舗一覧(#4)は規約で公開できないため閉じ、公開不可の1行(#6)と手元で作るスクリプトに。",
      "The McDonald's store list (#4) was closed because its terms forbid it; replaced by a one-line entry (#6) and a script to build it locally.")],
    [C.slate, t("👀 AI が見られない画面", "👀 Screens the AI cannot see"), t("作業環境から Google と公開アプリに届かず、地図の見た目や OR 検索の結果はスマホで確かめてもらった。",
      "The sandbox could not reach Google or the live app, so the map look and the OR search results were checked on the owner's phone.")],
    [C.gh, t("🔀 同じファイルの取り合い", "🔀 Edits to the same file"), t("どの PR も companies.csv の末尾に1行足すので、後からマージする側でぶつかった。全社の行を残して直した。",
      "Every PR appended a line to companies.csv, so later merges conflicted; resolved by keeping every company's line.")],
  ];
  p.forEach((v, i) => card(s, 0.6 + (i % 3) * 4.07, 1.75 + Math.floor(i / 3) * 2.6, 3.9, 2.45, v[1], v[2], v[0], { bs: 13.5, hs: 15 }));
}

// 13. 数字の表
{
  const s = base(t("数字で見る(2026-12-20 時点)", "By the numbers (as of 2026-12-20)"),
    { lead: t("店数は data/stores/*.csv の行数。PR の数は GitHub のもの。", "Store counts are rows in data/stores/*.csv; PR counts are from GitHub.") });
  const hdr = (v) => ({ text: v, options: { bold: true, color: C.paper, fill: { color: C.deep } } });
  const rows = [
    [hdr(t("会社(ピン)", "Company (pins)")), hdr(t("店数", "Stores")), hdr(t("取り方", "Source"))],
    [t("トリドール", "Toridoll"), "1,231", t("公式の店舗検索(Actions)", "Official store search (Actions)")],
    [t("クリレス", "Create Restaurants"), "971", t("公式 PDF", "Official PDF")],
    [t("すかいらーく(東京・神奈川)", "Skylark (Tokyo & Kanagawa)"), "904", t("公式の店舗検索(Actions)", "Official store search (Actions)")],
    [t("サンマルク", "Saint Marc"), "851", t("公式の店舗検索+ブランドのサイト", "Official search + brand sites")],
    [t("ジョイフル", "Joyfull"), "616", t("公式の店舗検索(Actions)", "Official store search (Actions)")],
    [t("大庄", "Daisyo"), "272", t("公式の店舗検索(Actions)", "Official store search (Actions)")],
    [t("ヴィア", "Via"), "263", t("公式 PDF", "Official PDF")],
    [t("WDI", "WDI"), "149", t("公式の店舗検索(Actions)", "Official store search (Actions)")],
    [t("きちり", "Kichiri"), "123", t("公式の対象店舗 PDF(Actions)", "Official store PDF (Actions)")],
    [t("あさくま", "Asakuma"), "85", t("公式の店舗一覧(Actions)", "Official store list (Actions)")],
    [{ text: t("合計", "Total"), options: { bold: true } }, { text: "5,465", options: { bold: true } }, ""],
  ];
  s.addTable(rows, { x: 0.6, y: 1.75, w: 7.4, colW: [2.9, 1.2, 3.3], fontFace: F, fontSize: 12.5, color: C.ink, border: { type: "solid", color: C.line, pt: 1 }, rowH: 0.4, valign: "middle", fill: { color: C.paper } });
  const k = [
    [C.blue, "20", t("リンクだけの会社", "link-only companies")],
    [C.amber, "33", t("PR(マージ31・見送り1・確認待ち1)", "PRs (31 merged, 1 dropped, 1 waiting)")],
    [C.osm, "103 → 18", t("点検した駅 → 直した駅", "stations checked → fixed")],
    [C.gh, "5", t("毎月動く Actions のワークフロー", "monthly Actions workflows")],
  ];
  k.forEach((v, i) => {
    const y = 1.75 + i * 1.25;
    box(s, 8.3, y, 4.45, 1.1, C.mist, C.line);
    txt(s, v[1], 8.45, y + 0.12, 2.5, 0.85, { fontSize: 26, bold: true, color: v[0], valign: "middle" });
    txt(s, v[2], 10.95, y + 0.12, 1.75, 0.85, { fontSize: 12.5, color: C.sub, valign: "middle" });
  });
}

// 14. まだ確かめていないこと
{
  const s = base(t("まだ確かめていないこと・これから", "Not yet checked, and what's next"),
    { lead: t("PR の説明と作業メモに「確かめていない」と書いたもの。", "Items marked “not yet verified” in PR descriptions and work notes.") });
  const items = [
    t("Google マップでたくさんの店名を OR でつないだ検索が、実際にどこまで出るか(スマホで試してもらう)", "How far a Google Maps search with many brands joined by OR actually works (to be tried on the phone)"),
    t("Maps Embed API の鍵はまだ設定していない(設定すれば地図がアプリ内に出る)", "No Maps Embed API key yet (with one, maps would appear inside the app)"),
    t("駅の位置の PR #31 はマージ待ち。OpenStreetMap で見つからなかった61駅は手書きの値のまま", "Station PR #31 awaits merge; 61 stations not found in OpenStreetMap still use hand-typed values"),
    t("自分だけ見る仕組み(#13)の非公開リポジトリ・トークン・Secrets はまだ用意していない", "The private repo, token and Secrets for the private view (#13) are not set up yet"),
    t("読み込みを速くする作業と、3社の追加が進行中。しまむらはサイトが取得を断るため方針を相談中", "Faster loading and three more companies are in progress; Shimamura's site refuses fetching, so the approach is being discussed"),
    t("このスライドの画面の絵はイメージで、実際の画面を撮ったものではない", "Screens in these slides are illustrations, not real screenshots"),
  ];
  items.forEach((v, i) => {
    const y = 1.8 + i * 0.83;
    s.addShape(pptx.ShapeType.ellipse, { x: 0.65, y: y + 0.12, w: 0.3, h: 0.3, fill: { color: C.amber }, line: { color: C.amber } });
    txt(s, v, 1.15, y, 11.5, 0.75, { fontSize: 14.5, valign: "middle" });
  });
}

// 15. 参考
{
  const s = base(t("参考資料", "References"), {});
  const r = [
    ["https://yuutai-map.streamlit.app/", t("公開しているアプリ", "The live app")],
    ["github.com/w-index-m/Shareholder_benefit_map", t("リポジトリ(PR #1〜#33 の説明に詳しい経緯)", "Repository (PR #1–#33 descriptions hold the details)")],
    ["README.md", t("使い方・データの形・公開できない会社の扱い・自分だけ見る設定", "Usage, data format, non-public companies, private view setup")],
    [t("docs/claude-github-streamlit-flow.ja.md", "docs/claude-github-streamlit-flow.en.md"), t("このスライドと同じ内容の文章版", "Text version of these slides")],
    ["data/companies.csv", t("会社の一覧(出典・基準日・公開してよいか)", "Company list (source, date, public or not)")],
    ["openstreetmap.org / nominatim.org", t("地図のタイル・住所と駅の位置(© OpenStreetMap contributors)", "Map tiles, address and station positions (© OpenStreetMap contributors)")],
    ["developers.google.com/maps", t("Google マップの検索 URL・Maps Embed API", "Google Maps search URLs and the Maps Embed API")],
    ["docs.streamlit.io/deploy", t("Streamlit Community Cloud への公開", "Deploying to Streamlit Community Cloud")],
  ];
  r.forEach((v, i) => {
    const y = 1.35 + i * 0.68;
    txt(s, v[0], 0.6, y, 6.0, 0.55, { fontSize: 14, bold: true, color: C.deep, valign: "middle" });
    txt(s, v[1], 6.7, y, 6.0, 0.55, { fontSize: 13, color: C.sub, valign: "middle" });
  });
}

// pptxgenjs 3.12 の素の出力は無圧縮でフォルダの項目を含み、[Content_Types].xml が先頭にない。
// PowerPoint が読み込めなかったため、[Content_Types].xml を先頭に、フォルダの項目なし・deflate で詰め直す。
const JSZip = require("jszip");
const fs = require("fs");
pptx.write({ outputType: "nodebuffer" }).then(async buf => {
  const src = await JSZip.loadAsync(buf);
  const names = Object.keys(src.files).filter(n => !src.files[n].dir);
  names.sort((a, b) => (a === "[Content_Types].xml" ? -1 : b === "[Content_Types].xml" ? 1 : 0));
  const out = new JSZip();
  for (const n of names) out.file(n, await src.file(n).async("nodebuffer"), { createFolders: false });
  const data = await out.generateAsync({ type: "nodebuffer", compression: "DEFLATE", compressionOptions: { level: 6 } });
  fs.writeFileSync(OUT, data);
  console.log("wrote", OUT);
});
