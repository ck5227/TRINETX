# TriNetX 研究操作指南

一份給臨床研究人員的 TriNetX 中文自學教材，以靜態網站形式發布於 GitHub Pages。

內容按照「真正做一篇研究的順序」編排：建立研究案 → Query Builder 建立世代 →
Explore Cohort 檢視 → Analytics 配對與存活分析 → 敏感度分析 → 撰寫 Protocol 與 Code List。

## 網站結構

| 頁面 | 內容 |
| --- | --- |
| `index.html` | 總覽、五階段流程圖、學習路徑 |
| `01-start.html` | 帳號、登入、建立研究案、介面導覽 |
| `02-network.html` | 資料網絡選擇、七大類資料與編碼系統 |
| `03-query.html` | Query Builder、AND/OR 陷阱、ICD 階層、ATC 一藥多碼 |
| `04-criteria.html` | Instances / Unique instances / Related group / Time constraint |
| `05-cohort.html` | 以 GLP-1 青少年研究為例的世代建構實戰 |
| `06-explore.html` | Explore Cohort、Lab Value Range |
| `07-analytics.html` | Index event、baseline window、共變項、PSM |
| `08-outcomes.html` | Outcome 設定、KM/HR/log-rank 判讀、匯出 |
| `09-advanced.html` | 分層分析、CCA、lag period、競爭風險、IPTW、E-value |
| `10-protocol.html` | Protocol Summary 與 Code List 範本 |
| `11-pitfalls.html` | 常見陷阱與完整檢查清單 |
| `12-resources.html` | 官方資源、統計教材、方法學新證據、內容來源說明 |
| `13-radar.html` | 最新期刊研究（每週自動更新） |
| `14-debates.html` | 爭議題目：回顧或 TriNetX（每週自動更新） |
| `15-consensus.html` | 毒物處置：爭論與共識（每週自動更新） |
| `16-emerging.html` | 文獻缺口：TriNetX 沒人做的題目（每週自動更新） |
| `17-glossary.html` | 名詞對照 |

## 檔案配置

```
.
├── index.html, 01-*.html … 17-*.html   ← 產生出來的網頁（GitHub Pages 直接服務這些）
├── assets/
│   ├── style.css                       ← 樣式表（含深色模式）
│   └── site.js                         ← 深色模式切換、行動版選單、頁內目錄
├── _src/
│   ├── pages/*.html                    ← 內容原始檔（只有內文，沒有頁首頁尾）
│   └── fixfonts.py                     ← 把 SVG 內的字型變數展開成字面值
├── data/*.json                         ← 13–16 頁讀的資料，由 scripts/ 產生，不要手改
├── scripts/update_*.py                 ← 到 PubMed 抓資料；.github/workflows/radar.yml 每週一早上執行
├── trinetx-methods.md                  ← 方法學知識庫（給 AI 助理讀）
└── build.py                            ← 產生器：內容片段 + 版型 → 完整網頁
```

## 修改內容

**只改文字**：直接編輯 `_src/pages/` 底下對應的檔案，然後執行：

```bash
python build.py
```

根目錄的 HTML 會重新產生，把變更 commit 並 push 即可。

**改版型或選單**：編輯 `build.py`（`NAV` 決定側邊選單，`TEMPLATE` 決定頁面骨架），再執行一次 `python build.py`。

**新增一章**：在 `build.py` 的 `NAV` 加一列，並在 `_src/pages/` 建立同名檔案。
每個內容檔的第一行必須是中繼資料註解：

```html
<!--meta title=頁面標題|desc=給搜尋引擎看的一句話摘要-->
```

**新增含 SVG 圖的頁面**：寫完後先跑一次 `python _src/fixfonts.py` 再 `python build.py`。

## 本機預覽

```bash
python -m http.server 8000
```

然後開啟 <http://localhost:8000>。

> 直接用瀏覽器開啟本機 HTML 檔也可以，但部分瀏覽器對 `file://` 的處理不同，
> 建議用上面的方式預覽。

## 內容來源與授權

本站為**非官方**教材，內容依據 TriNetX 平台的實際操作流程整理並以原創文字撰寫，
知識架構參考自臺中榮民總醫院數位醫學部與奇美醫院 AI 中心的內部教學材料、
以及數篇已發表 TriNetX 研究的方法段落與補充資料。

**本站不重製上述教材的投影片畫面或平台截圖**，所有圖示均為配合說明另行繪製的 SVG 示意圖。

TriNetX 為 TriNetX, LLC 之商標，本站與該公司無隸屬或合作關係。
平台功能與介面會隨版本更新而異動；各機構可用的資料網絡與下載權限依合約而定，
實際操作請以登入後畫面與貴機構授權範圍為準。

本站內容僅供研究方法學習之用，不構成臨床決策建議。
