"""
pdf_parser.py
株主優待の「ご利用店舗のご案内」PDF から店舗を抜き出す。

- 表の形(店舗名 / 住所 / 電話番号 が列に並ぶ)の PDF は、文字の位置(x 座標)で
  列を分けて読む。クリエイト・レストランツの一覧はこの形。
- 見出し行(「北海道」「東京都」など)を都道府県として各行に付ける。
- 末尾の注記(ご利用いただけない店舗)を読み、該当する店舗に「不可」を付ける。

戻り値の店舗は store_data.STORE_COLUMNS の列名を持つ dict。
"""
from __future__ import annotations

import io
import re
import unicodedata
from pathlib import Path

from store_data import PREFS

TEL_RE = re.compile(r"^0\d{1,4}[-－]\d{1,4}[-－]\d{3,4}$")
TEL_PAGE_RE = re.compile(r"^(0\d{1,4}[-－]\d{1,4}[-－]\d{4})\d{1,3}$")  # 電話番号+ページ番号
TEL_IN_TEXT_RE = re.compile(r"0\d{1,4}[-－]\d{1,4}[-－]\d{3,4}")
AS_OF_RE = re.compile(r"[（(]\s*(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日\s*(?:現在|時点)\s*[）)]")
SECTION_RE = re.compile(r"^(" + "|".join(PREFS) + r")$")
GOLF_SECTION = "ゴルフ場内レストラン"
GOLF_NOTE = "ゴルフ場内レストラン(ゴルフプレーとレストラン利用時のみ・1人2,000円まで)"


def norm(s: str) -> str:
    """比べるための正規化(全角半角をそろえ、空白を消す)。"""
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s or ""))


def pref_of_address(addr: str) -> str:
    for p in PREFS:
        if addr.startswith(p):
            return p
    return ""


# ── 行の組み立て ──────────────────────────────────────────
def _page_lines(page, tol: float = 3.5):
    """同じ高さ(誤差 tol)の単語を 1 行にまとめる。電話番号だけ少し下にずれるため。"""
    words = []
    for w in page.extract_words():
        # ページの下の端にあるページ番号を外す。最後の行と同じ高さだと、見出しや電話番号に
        # くっついて読まれる(「宮城県 1」「027-373-78782」)ため。
        if w["top"] > page.height * 0.93:
            if w["text"].isdigit():
                continue
            m = TEL_PAGE_RE.match(w["text"])
            if m:
                w = dict(w, text=m.group(1))
        words.append(w)
    words.sort(key=lambda w: (w["top"], w["x0"]))
    lines: list[list] = []
    for w in words:
        if lines and abs(w["top"] - lines[-1][0]) <= tol:
            lines[-1][1].append(w)
        else:
            lines.append([w["top"], [w]])
    return [sorted(ws, key=lambda w: w["x0"]) for _, ws in lines]


def _columns(lines) -> tuple[float, float] | None:
    """住所の列と電話番号の列が始まる x 座標を、電話番号のある行から推定する。"""
    addr_xs, tel_xs = [], []
    for ws in lines:
        tel = [w for w in ws if TEL_RE.match(w["text"])]
        if not tel:
            continue
        tel_xs.append(round(tel[-1]["x0"]))
        rest = [w for w in ws if w is not tel[-1]]
        # 名前の列のあと、いちばん大きく空いている所が住所の始まり
        best_gap, best_x = 0.0, None
        for a, b in zip(rest, rest[1:]):
            gap = b["x0"] - a["x1"]
            if gap > best_gap:
                best_gap, best_x = gap, b["x0"]
        if best_x is not None and best_gap > 8:
            addr_xs.append(round(best_x))
    if len(tel_xs) < 3 or not addr_xs:
        return None
    addr_x = max(set(addr_xs), key=addr_xs.count)
    tel_x = max(set(tel_xs), key=tel_xs.count)
    return addr_x, tel_x


def parse_column_layout(pages) -> tuple[list[dict], dict]:
    """表の形の PDF を読む。戻り値は (店舗の行, meta)。

    meta: as_of(基準日 YYYY-MM-DD)、notes(注記の文)、tel_count(PDF 上の電話番号の数)
    """
    stores: list[dict] = []
    notes: list[str] = []
    as_of = ""
    tel_count = 0
    section = ""
    in_notes = False
    cols = None

    for page in pages:
        lines = _page_lines(page)
        c = _columns(lines)
        if c:
            cols = c  # ページごとに推定(推定できないページは前のページの値)
        for ws in lines:
            text = " ".join(w["text"] for w in ws)
            tel_count += len(TEL_IN_TEXT_RE.findall(text))
            if not as_of:
                m = AS_OF_RE.search(text)
                if m:
                    as_of = f"{int(m[1]):04d}-{int(m[2]):02d}-{int(m[3]):02d}"
                    continue
            if len(ws) == 1 and SECTION_RE.match(ws[0]["text"]):
                section, in_notes = ws[0]["text"], False
                continue
            if len(ws) == 1 and ws[0]["text"] == GOLF_SECTION:
                section, in_notes = GOLF_SECTION, False
                continue
            if text.startswith(("（注", "(注", "※")) or "・・・・・・" in text:
                in_notes = True
            if cols is None:
                continue
            addr_x, tel_x = cols
            tels = [w for w in ws if TEL_RE.match(w["text"]) and w["x0"] >= tel_x - 15]
            name_ws = [w for w in ws if w["x1"] <= addr_x + 2]
            addr_ws = [w for w in ws if w["x0"] >= addr_x - 2 and not any(w is t for t in tels)]
            is_store = not in_notes and section and name_ws and addr_ws
            if not is_store:
                if in_notes and not text.strip().isdigit():  # ページ番号は捨てる
                    notes.append(text)
                continue
            name_words = [w["text"] for w in name_ws]
            address = " ".join(w["text"] for w in addr_ws)
            golf = section == GOLF_SECTION
            pref = section if section in PREFS else pref_of_address(address)
            if golf and pref and address.startswith(pref):
                address = address[len(pref):]
            stores.append({
                "店舗名": " ".join(name_words),
                "住所": address,
                "電話番号": tels[-1]["text"].replace("－", "-") if tels else "",
                "都道府県": pref,
                "ブランド": GOLF_SECTION if golf else name_words[0],
                "利用可否": "条件付き" if golf else "可",
                "備考": GOLF_NOTE if golf else "",
            })
    return stores, {"as_of": as_of, "notes": notes, "tel_count": tel_count}


# ── 注記の「ご利用いただけない店舗」 ─────────────────────────
def _split_top(s: str, sep: str = "、") -> list[str]:
    """括弧の外にある区切りだけで分ける。"""
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch in "（(":
            depth += 1
        elif ch in "）)":
            depth = max(0, depth - 1)
        if ch == sep and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return [x.strip(" 　。") for x in out if x.strip(" 　。")]


def excluded_entries(notes: list[str]) -> list[tuple[list[str], str]]:
    """注記から「使えない店舗」を取り出す。

    各要素は (店舗名・住所に全部含まれるべき語, 補足)。
    例: 「レフボン（フードトラック、コープさっぽろ神楽店）」
        → (["レフボン", "フードトラック"], ""), (["レフボン", "コープさっぽろ神楽店"], "")
        「関SA（上り）（フードコート・テイクアウト）」→ (["関SA", "上り"], "フードコート・テイクアウト")
    """
    text = "".join(notes)  # PDF の折り返しで語が切れているので、つないでから読む
    m = re.search(r"下記の店舗では.*?ご利用いただけません。(.*?)(?:・・・|$)", text, re.S)
    if not m:
        return []
    body = re.sub(r"^※.*?ご注意ください。", "", m.group(1).strip())
    entries = []
    for part in _split_top(body):
        groups = re.findall(r"[（(]([^（）()]*)[）)]", part)
        head = re.sub(r"[（(][^（）()]*[）)]", "", part).strip()
        if not groups:
            entries.append(([head], ""))
            continue
        # 最初の括弧は「どの店か」の並び。2つ目以降(フードコート等)は「その一部だけ不可」の補足
        extra = "・".join(groups[1:])
        for item in _split_top(groups[0]):
            entries.append(([head, item], extra))
    return entries


def apply_exclusions(stores: list[dict], entries) -> list[str]:
    """該当する店舗の利用可否を「不可」(補足があれば「一部不可」)にする。

    どの店にも当たらなかった項目を返す(一覧に載っていない店がほとんど)。
    """
    unmatched = []
    for terms, extra in entries:
        nt = [norm(t) for t in terms if norm(t)]
        hit = False
        for s in stores:
            target = norm(s["店舗名"] + s["住所"])
            if nt and all(t in target for t in nt):
                label = "".join(terms[:1]) + (f"（{terms[1]}）" if len(terms) > 1 else "")
                if extra:
                    s["利用可否"] = "一部不可"
                    s["備考"] = f"注記: {label}の{extra}では利用不可"
                else:
                    s["利用可否"] = "不可"
                    s["備考"] = "注記で株主優待券の利用不可"
                hit = True
        if not hit:
            unmatched.append(" ".join(terms))
    return unmatched


# ── 予備: 表の形でない PDF 用の簡易パーサー ──────────────────
def _parse_plain_lines(full_text: str) -> list[dict]:
    stores, pref = [], ""
    addr_re = re.compile(r"^(?:%s)?\S{1,6}?[市区町村郡]" % "|".join(PREFS))
    for line in full_text.split("\n"):
        line = line.strip()
        if SECTION_RE.match(line):
            pref = line
            continue
        m = TEL_IN_TEXT_RE.search(line)
        if not m:
            continue
        parts = line[:m.start()].split()
        idx = next((i for i, p in enumerate(parts) if i and addr_re.match(p)), None)
        if idx is None:
            continue
        stores.append({
            "店舗名": " ".join(parts[:idx]), "住所": " ".join(parts[idx:]),
            "電話番号": m.group(), "都道府県": pref or pref_of_address(parts[idx]),
            "ブランド": parts[0], "利用可否": "可", "備考": "",
        })
    return stores


def parse_pdf_bytes(data: bytes, company: str) -> tuple[list[dict], dict]:
    import pdfplumber

    with pdfplumber.open(io.BytesIO(data)) as pdf:
        stores, meta = parse_column_layout(pdf.pages)
        if not stores:
            full = "\n".join((p.extract_text() or "") for p in pdf.pages)
            stores = _parse_plain_lines(full)
            meta = {"as_of": "", "notes": [], "tel_count": len(TEL_IN_TEXT_RE.findall(full))}
    entries = excluded_entries(meta["notes"])
    meta["excluded_unmatched"] = apply_exclusions(stores, entries)
    meta["excluded_entries"] = len(entries)
    for s in stores:
        s["会社"] = company
    return stores, meta


def company_from_filename(name: str) -> str:
    stem = Path(name).stem
    return re.sub(r"\d+|株主優待|優待|案内|_|\s", "", stem).strip() or stem


def extract_stores_from_pdf(source, source_type: str = "upload", company: str | None = None) -> list[dict]:
    """アプリで PDF をアップロードしたとき用(緯度経度は付かない)。"""
    if source_type == "upload":
        data = source.read()
        source.seek(0)
        name = getattr(source, "name", "upload.pdf")
    else:
        data = Path(source).read_bytes()
        name = str(source)
    stores, _ = parse_pdf_bytes(data, company or company_from_filename(name))
    return stores
