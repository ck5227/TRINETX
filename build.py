#!/usr/bin/env python3
"""
TriNetX 教學網站 — 靜態頁面產生器

用法：  python build.py
作用：  讀取 _src/pages/*.html 的內容片段，套上共用的頂欄／側邊選單／頁尾，
        輸出成根目錄下的完整 HTML 檔案，可直接由 GitHub Pages 服務。

每個片段檔的第一行是中繼資料註解：
    <!--meta title=頁面標題|desc=頁面摘要-->
"""
from __future__ import annotations
import re
import pathlib
import datetime
import hashlib
import html as htmllib
import json

ROOT = pathlib.Path(__file__).parent
SRC = ROOT / "_src" / "pages"

SITE_TITLE = "TriNetX 研究操作指南"
SITE_TAGLINE = "REAL-WORLD DATA / 臨床研究"
SITE_URL = "https://trinetx.tox.tw/"

# 側邊選單結構：(章節標題, [(檔名, 編號, 顯示名稱), ...])
NAV = [
    ("每週自動更新", [
        ("13-radar.html", "", "最新期刊研究"),
        ("14-debates.html", "", "爭議題目：回顧或 TriNetX"),
        ("15-consensus.html", "", "毒物處置：爭論與共識"),
        ("16-emerging.html", "", "新出現的爭議：TriNetX 沒人做"),
    ]),
    ("入門", [
        ("index.html", "", "總覽與學習路徑"),
        ("01-start.html", "01", "帳號、登入與建立研究"),
        ("02-network.html", "02", "資料網絡與資料模型"),
    ]),
    ("建立世代", [
        ("03-query.html", "03", "Query Builder 條件建立"),
        ("04-criteria.html", "04", "四個條件篩選工具"),
        ("05-cohort.html", "05", "世代建構實戰"),
        ("06-explore.html", "06", "Explore Cohort 與檢驗值"),
    ]),
    ("分析", [
        ("07-analytics.html", "07", "分析設定與 PSM"),
        ("08-outcomes.html", "08", "Outcome 與結果判讀"),
        ("09-advanced.html", "09", "分層與敏感度分析"),
    ]),
    ("寫作與品管", [
        ("10-protocol.html", "10", "研究計畫與 Code List"),
        ("11-pitfalls.html", "11", "常見陷阱與檢查清單"),
        ("12-resources.html", "12", "資源與延伸閱讀"),
        ("17-glossary.html", "附", "名詞速查"),
    ]),
]

ORDER = [(f, n, t) for _, items in NAV for (f, n, t) in items]

MARK = (
    '<svg class="mark" viewBox="0 0 32 32" fill="none" aria-hidden="true">'
    '<rect x="1.2" y="1.2" width="29.6" height="29.6" rx="7.5" '
    'fill="var(--brand-soft)" stroke="var(--brand)" stroke-width="1.6"/>'
    '<circle cx="10" cy="10.5" r="3.1" fill="var(--brand)"/>'
    '<circle cx="22" cy="10.5" r="3.1" fill="var(--brand)" opacity=".45"/>'
    '<circle cx="16" cy="22" r="3.1" fill="var(--brand)" opacity=".75"/>'
    '<path d="M12.4 12.4 15 19.2M19.6 12.4 17 19.2M13.1 10.5h5.8" '
    'stroke="var(--brand)" stroke-width="1.5" stroke-linecap="round"/></svg>'
)

TEMPLATE = """<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — {site}</title>
<meta name="description" content="{desc}">
<meta property="og:title" content="{title} — {site}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="article">
<meta property="og:url" content="{url}">
<link rel="canonical" href="{url}">
<meta name="theme-color" content="#f6f5f0" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0c1015" media="(prefers-color-scheme: dark)">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Noto+Sans+TC:wght@400;500;700&family=Noto+Serif+TC:wght@600;700&display=swap">
<link rel="stylesheet" href="assets/style.css?v={ver}">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><text y='26' font-size='26'>&#x1F9EA;</text></svg>">
</head>
<body>
<header class="topbar">
  <div class="topbar-in">
    <a class="brand" href="index.html">{mark}<span>{site}<small>{tagline}</small></span></a>
    <span class="spacer"></span>
    <div class="search" id="search">
      <input type="search" id="searchInput" placeholder="搜尋全站…" aria-label="搜尋全站" autocomplete="off">
      <kbd>/</kbd>
      <div class="search-results" id="searchResults" role="listbox" hidden></div>
    </div>
    <a class="toplink" href="13-radar.html"><span class="dot"></span>每週自動更新</a>
    <a class="toplink" href="https://tox.tw/" target="_blank" rel="noopener">臨床毒物學精要 ↗</a>
    <button class="iconbtn" id="navToggle" aria-label="開關選單" aria-expanded="false">☰ 目錄</button>
    <button class="iconbtn" id="themeToggle" aria-label="切換深色模式">◐</button>
  </div>
  <div class="progress" id="progress"></div>
</header>

<div class="layout">
  <nav class="sidebar" id="sidebar">
{nav}
  </nav>
  <main>
{body}
{pagenav}
  </main>
</div>

<footer class="site">
  <div class="in">
    <div>
      <div class="fbrand">{mark}{site}</div>
      <p>供臨床研究人員自學使用的非官方整理。</p>
      <p>內容依據 TriNetX 平台實際操作流程重新撰寫；TriNetX 為 TriNetX, LLC 之商標，本站與該公司無隸屬關係。</p>
      <p>平台功能與介面可能隨版本更新而異動，實際操作請以登入後畫面與貴機構合約範圍為準。</p>
      <span class="stamp">最後更新 {date}</span>
    </div>
    <div>
      <h5>每週自動更新</h5>
      <ul>
        <li><a href="13-radar.html">最新期刊研究</a></li>
        <li><a href="14-debates.html">爭議題目：回顧或 TriNetX</a></li>
        <li><a href="15-consensus.html">毒物處置：爭論與共識</a></li>
        <li><a href="16-emerging.html">新出現的爭議</a></li>
      </ul>
      <h5 style="margin-top:1.2rem">相關網站</h5>
      <ul><li><a href="https://tox.tw/" target="_blank" rel="noopener">臨床毒物學精要 tox.tw ↗</a></li></ul>
    </div>
  </div>
</footer>
<button class="totop" id="totop" aria-label="回到頁首">↑</button>
<div class="scrim" id="scrim" hidden></div>

<script src="assets/site.js?v={ver}"></script>
</body>
</html>
"""


def build_nav(current: str) -> str:
    out = []
    for section, items in NAV:
        live = '<span class="live" title="每週自動更新"></span>' if section == "每週自動更新" else ""
        out.append(f'    <h4>{live}{section}</h4>')
        for fn, num, label in items:
            cls = ' class="active"' if fn == current else ""
            n = f'<span class="n">{num}</span>' if num else ""
            out.append(f'    <a href="{fn}"{cls}>{n}{label}</a>')
    return "\n".join(out)


def build_pagenav(current: str) -> str:
    idx = [f for f, _, _ in ORDER].index(current)
    prev_ = ORDER[idx - 1] if idx > 0 else None
    next_ = ORDER[idx + 1] if idx < len(ORDER) - 1 else None
    if not prev_ and not next_:
        return ""
    parts = ['<nav class="pagenav">']
    if prev_:
        parts.append(
            f'<a class="prev" href="{prev_[0]}"><div class="d">上一章</div>'
            f'<div class="t">← {prev_[2]}</div></a>'
        )
    if next_:
        parts.append(
            f'<a class="next" href="{next_[0]}"><div class="d">下一章</div>'
            f'<div class="t">{next_[2]} →</div></a>'
        )
    parts.append("</nav>")
    return "    " + "\n    ".join(parts)


HERO_RE = re.compile(r'<p class="eyebrow">.*?</p>\s*<h1>.*?</h1>\s*(?:<p class="lede">.*?</p>)?', re.S)


def wrap_hero(body: str, num: str) -> str:
    """把頁首的小標＋大標題＋引言包成 <header class="hero">；章節頁加上大章號浮水印。"""
    attr = f' data-n="{num}"' if num else ""
    return HERO_RE.sub(lambda m: f'<header class="hero"{attr}>\n{m.group(0)}\n</header>', body, count=1)


TAG_RE = re.compile(r"<[^>]+>")
DROP_RE = re.compile(r"<(script|style|svg).*?</>", re.S | re.I)
SECTION_RE = re.compile(r'<h2 id="([^"]+)"[^>]*>(.*?)</h2>', re.S)


def plain(fragment: str) -> str:
    text = TAG_RE.sub(" ", DROP_RE.sub(" ", fragment))
    return re.sub(r"\s+", " ", htmllib.unescape(text)).strip()


def search_entries(fn: str, title: str, body: str) -> list[dict]:
    """每頁切成「頁首」與各個 h2 小節，供全站搜尋。"""
    body = DROP_RE.sub(" ", body)
    marks = list(SECTION_RE.finditer(body))
    first = marks[0].start() if marks else len(body)
    out = [{"u": fn, "p": title, "h": "", "t": plain(body[:first])[:600]}]
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(body)
        out.append({"u": f"{fn}#{m.group(1)}", "p": title, "h": plain(m.group(2)),
                    "t": plain(body[m.end():end])[:1500]})
    return out


META_RE = re.compile(r"^<!--meta\s+(.*?)-->\s*", re.S)


def parse(text: str) -> tuple[dict, str]:
    m = META_RE.match(text)
    if not m:
        raise SystemExit("片段檔缺少 <!--meta ...--> 第一行")
    meta = {}
    for pair in m.group(1).split("|"):
        k, _, v = pair.partition("=")
        meta[k.strip()] = v.strip()
    return meta, text[m.end():]


def main() -> None:
    date = datetime.date.today().isoformat()
    known = {f for f, _, _ in ORDER}
    built = 0
    nums = {f: n for f, n, _ in ORDER}
    # 樣式或程式改了，網址就跟著變，避免讀者看到快取的舊版
    ver = hashlib.sha1(b"".join((ROOT / "assets" / x).read_bytes() for x in ("style.css", "site.js"))).hexdigest()[:8]
    index = []
    for fn in sorted(known):
        src = SRC / fn
        if not src.exists():
            print(f"  略過（尚未撰寫）：{fn}")
            continue
        meta, body = parse(src.read_text(encoding="utf-8"))
        html = TEMPLATE.format(
            title=meta.get("title", fn),
            desc=meta.get("desc", ""),
            site=SITE_TITLE,
            tagline=SITE_TAGLINE,
            mark=MARK,
            nav=build_nav(fn),
            body=wrap_hero(body.rstrip(), nums[fn]),
            pagenav=build_pagenav(fn),
            date=date,
            ver=ver,
            url=SITE_URL + ("" if fn == "index.html" else fn),
        )
        (ROOT / fn).write_text(html, encoding="utf-8")
        index += search_entries(fn, meta.get("title", fn), body)
        built += 1
        print(f"  產生：{fn}")
    # 網站地圖與 404 頁
    urls = "".join(f"<url><loc>{SITE_URL}{'' if f == 'index.html' else f}</loc><lastmod>{date}</lastmod></url>"
                   for f, _, _ in ORDER if (ROOT / f).exists())
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n', encoding="utf-8")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}sitemap.xml\n", encoding="utf-8")
    nf_body = (
        '<p class="eyebrow">404</p>\n<h1>找不到這一頁</h1>\n'
        '<p class="lede">網址可能打錯了，或這一頁已經改名。可以用右上角的搜尋框找找看，或從左側目錄挑一章開始。</p>'
    )
    nf_tiles = (
        '\n<div class="grid c2">\n'
        '<a class="tile" href="index.html"><div class="k">START</div><h3>總覽與學習路徑</h3><p>從頭開始讀</p></a>\n'
        '<a class="tile" href="13-radar.html"><div class="k">WEEKLY</div><h3>最新期刊研究</h3>'
        '<p>每週自動更新的 TriNetX 高分論文</p></a>\n</div>'
    )
    notfound = TEMPLATE.format(
        title="找不到這一頁", desc="", site=SITE_TITLE, tagline=SITE_TAGLINE, mark=MARK, nav=build_nav(""),
        body=wrap_hero(nf_body, "") + nf_tiles, pagenav="", date=date, ver=ver, url=SITE_URL + "404.html")
    # 404 頁可能出現在任何路徑下，相對連結一律改成從網站根目錄起算
    notfound = re.sub(r'(href|src)="(?!https?:|/|#|data:)([^"]+)"', r'\1="/\2"', notfound)
    (ROOT / "404.html").write_text(notfound, encoding="utf-8")
    (ROOT / "assets" / "search.json").write_text(
        json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"完成，共 {built} 頁；搜尋索引 {len(index)} 段。")


if __name__ == "__main__":
    main()
