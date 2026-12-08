#!/usr/bin/env python3
"""
新出現的爭議 — 自動找題目

和 update_debates.py（人工整理的固定題目）不同，這支程式完全自動：
  1. 到 PubMed 找近 18 個月、急重症／毒藥物／GLP-1／lithium 領域裡，
     標題或摘要出現「爭議、結果不一致、安全訊號」字眼的論文（只留白名單期刊）。
  2. 用每篇論文的 MeSH 標目與副標目，拆出「暴露（藥物／處置）× 結果（疾病）」。
  3. 同一組「暴露 × 結果」的論文歸成一個題目，再查 PubMed
     有沒有標題或摘要提到 TriNetX 的論文。
結果寫成 data/emerging.json 給 16-emerging.html 讀取。只用 Python 標準函式庫。

這是線索產生器，不是判決：MeSH 拆解會出錯、TriNetX 論文可能漏查，頁面上有說明。
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from update_radar import journal_tier  # noqa: E402  期刊白名單與排除清單共用

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "emerging.json"
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"

MONTHS = 18          # 往回看多久
MONTHS_BY_AREA = {"tox": 36, "lithium": 36}   # 論文少的領域看久一點
PER_AREA = 3000      # 每個領域最多看幾篇訊號論文（先看期刊，白名單內才抓全文資料）
MAX_TOPICS = 40      # 每個領域最多列幾個題目
MAX_CHECKS = 90      # 每個領域最多查幾組（控制執行時間）
MAX_TRINETX = 3      # TriNetX 論文超過這個數就不列（已經有人做了）

# 什麼算「爭議訊號」
SIGNAL = ('(controversy[ti] OR controversies[ti] OR controversial[tiab] OR debate[ti] OR debated[tiab]'
          ' OR "pro-con"[ti] OR "conflicting results"[tiab] OR "conflicting evidence"[tiab] OR "conflicting data"[tiab]'
          ' OR "inconsistent results"[tiab] OR "inconsistent findings"[tiab] OR "mixed results"[tiab]'
          ' OR "remains unclear"[tiab] OR "remain unclear"[tiab] OR "remains uncertain"[tiab] OR "remain uncertain"[tiab]'
          ' OR "safety signal"[tiab] OR "safety signals"[tiab] OR disproportionality[tiab] OR pharmacovigilance[ti]'
          ' OR "safety concern"[tiab] OR "safety concerns"[tiab])')
LIMITS = ('AND english[la] NOT ("case reports"[pt] OR "published erratum"[pt] OR "retracted publication"[pt])'
          ' NOT (animals[mh] NOT humans[mh])')

GLP1 = ('("glucagon-like peptide-1 receptor agonists"[mh] OR "GLP-1"[ti] OR "glucagon-like peptide-1"[ti]'
        ' OR semaglutide[ti] OR tirzepatide[ti] OR liraglutide[ti] OR dulaglutide[ti] OR incretin[ti])')
LITHIUM = '("lithium compounds"[mh] OR lithium[mh] OR lithium[ti]) NOT (battery[tiab] OR batteries[tiab])'

AREAS = [
    ("crit", "急重症",
     '("critical care"[majr] OR "critical illness"[majr] OR sepsis[majr] OR "shock, septic"[majr] OR "heart arrest"[majr]'
     ' OR "respiratory distress syndrome"[majr] OR "emergency service, hospital"[majr] OR "resuscitation"[majr]'
     ' OR "critically ill"[ti] OR "intensive care"[ti] OR sepsis[ti] OR "septic shock"[ti] OR "cardiac arrest"[ti]'
     ' OR "emergency department"[ti])'),
    ("tox", "毒藥物",
     '(poisoning[majr] OR "drug overdose"[majr] OR "substance withdrawal syndrome"[majr] OR antidotes[majr]'
     ' OR "snake bites"[majr] OR poisoning[ti] OR overdose[ti] OR intoxication[ti] OR envenomation[ti] OR antidote[ti])'),
    ("glp1", "GLP-1", GLP1),
    ("lithium", "Lithium", LITHIUM),
]

# MeSH 副標目 → 這個標目在論文裡扮演的角色
X_QUAL = {"adverse effects", "therapeutic use", "administration & dosage", "poisoning", "toxicity"}
Y_QUAL = {"chemically induced", "etiology", "epidemiology", "prevention & control", "mortality",
          "drug therapy", "therapy", "complications", "diagnosis"}

# 把同類藥物併成一個暴露，查 TriNetX 時用對應的查詢式
CANON = [
    (re.compile(r"glucagon-like peptide|semaglutide|tirzepatide|liraglutide|dulaglutide|exenatide|incretin", re.I),
     "GLP-1 RA", GLP1.replace("[ti]", "[tiab]")),
    (re.compile(r"^lithium", re.I), "Lithium", "lithium[tiab]"),
]
# 太籠統、當結果沒有意義的標目
Y_STOP = {
    "glp1": {"Diabetes Mellitus, Type 2", "Obesity", "Overweight", "Diabetes Mellitus", "Weight Loss", "Obesity, Morbid"},
    "lithium": {"Bipolar Disorder", "Mood Disorders", "Bipolar and Related Disorders"},
    "crit": {"Critical Illness", "Emergency Service, Hospital", "Critical Care", "Intensive Care Units"},
    "tox": {"Poisoning", "Drug Overdose"},
}
ANY_STOP = {"Drug-Related Side Effects and Adverse Reactions", "Adverse Drug Reaction Reporting Systems",
            "Pharmacovigilance", "Hypoglycemic Agents", "Product Surveillance, Postmarketing", "Randomized Controlled Trials as Topic",
            "Practice Guidelines as Topic", "Research Design", "Hospital Mortality", "Treatment Outcome", "Risk Factors",
            "Biomarkers", "Dietary Supplements", "Occupational Exposure", "Environmental Exposure"}


def http(url: str, data: bytes | None = None, timeout: int = 90) -> bytes:
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=timeout) as r:
                body = r.read()
            time.sleep(0.36)
            return body
        except Exception as exc:
            wait = 3 * (attempt + 1)
            print(f"  重試（{exc}），{wait}s", file=sys.stderr)
            time.sleep(wait)
    raise SystemExit("PubMed 連線失敗，保留舊資料不更新")


def esearch(term: str, **extra) -> dict:
    p = {"db": "pubmed", "term": term, "retmode": "json", "tool": "trinetx-radar", "email": "noreply@example.com", **extra}
    return json.loads(http(EUTILS + "esearch.fcgi", urllib.parse.urlencode(p).encode()))["esearchresult"]


def efetch(ids: list[str]) -> list[dict]:
    out = []
    for i in range(0, len(ids), 150):
        p = {"db": "pubmed", "id": ",".join(ids[i:i + 150]), "retmode": "xml", "tool": "trinetx-radar",
             "email": "noreply@example.com"}
        root = ET.fromstring(http(EUTILS + "efetch.fcgi", urllib.parse.urlencode(p).encode()))
        for art in root.iter("PubmedArticle"):
            mc = art.find("MedlineCitation")
            a = mc.find("Article")
            heads = []
            for mh in mc.iter("MeshHeading"):
                d = mh.find("DescriptorName")
                quals = [(q.text or "", q.get("MajorTopicYN") == "Y") for q in mh.findall("QualifierName")]
                major = d.get("MajorTopicYN") == "Y" or any(m for _, m in quals)
                if d.get("Type") == "Geographic":   # 國家、地區不是研究題目
                    continue
                heads.append({"d": d.text or "", "major": major, "q": {q.lower() for q, _ in quals}})
            year = (a.findtext("Journal/JournalIssue/PubDate/Year")
                    or (a.findtext("Journal/JournalIssue/PubDate/MedlineDate") or "")[:4])
            out.append({
                "p": mc.findtext("PMID"),
                "t": "".join(a.find("ArticleTitle").itertext()).strip().rstrip("."),
                "j": mc.findtext("MedlineJournalInfo/MedlineTA") or "",
                "y": year,
                "chem": {(c.findtext("NameOfSubstance") or "").lower() for c in mc.iter("Chemical")},
                "heads": heads,
            })
    return out


def whitelisted(ids: list[str]) -> list[str]:
    """用 esummary 先看期刊，只留白名單期刊的 PMID（比直接抓全部 XML 輕得多）。"""
    keep = []
    for i in range(0, len(ids), 300):
        p = {"db": "pubmed", "id": ",".join(ids[i:i + 300]), "retmode": "json", "tool": "trinetx-radar",
             "email": "noreply@example.com"}
        r = json.loads(http(EUTILS + "esummary.fcgi", urllib.parse.urlencode(p).encode()))["result"]
        keep += [pid for pid in r.get("uids", []) if journal_tier(r[pid].get("source", "")) > 0]
    return keep


def canon(name: str) -> tuple[str, str | None]:
    for rx, label, query in CANON:
        if rx.search(name):
            return label, query
    return name, None


def text_form(desc: str) -> str:
    """MeSH 的倒裝寫法（Optic Neuropathy, Ischemic）轉回一般語序，供標題／摘要搜尋。"""
    parts = [p.strip() for p in desc.split(",")]
    return " ".join(reversed(parts)) if len(parts) == 2 else desc


def term_query(name: str) -> str:
    label, q = canon(name)
    if q:
        return q
    return f'"{name}"[mh] OR "{text_form(name)}"[tiab]'


def split_xy(paper: dict, area: str) -> tuple[list[str], list[str], bool]:
    """回傳 (暴露清單, 結果清單, 暴露是否為藥物)。只看主要標目；沒有就退而看全部。"""
    for majors_only in (True, False):
        xs, ys = [], []
        for h in paper["heads"]:
            if majors_only and not h["major"]:
                continue
            d = h["d"]
            if d in ANY_STOP:
                continue
            # 暴露：固定的藥物類別，或副標目標明是「使用／不良反應／中毒」者（檢驗項目、酵素不算）
            if canon(d)[1] is not None or (h["q"] & X_QUAL and not h["q"] & {"chemically induced", "etiology", "drug therapy", "therapy"}):
                xs.append(d)
            elif h["q"] & Y_QUAL and d not in Y_STOP.get(area, ()):
                ys.append(d)
        if xs and ys:
            break
    if area in ("glp1", "lithium"):   # 這兩個領域暴露是固定的
        want = "GLP-1 RA" if area == "glp1" else "Lithium"
        xs = [x for x in xs if canon(x)[0] == want][:1] or [want]
    drug = any(x.lower() in paper["chem"] or canon(x)[1] for x in xs)
    return xs[:2], ys[:3], drug


def main() -> None:
    try:
        prev = json.loads(OUT.read_text(encoding="utf-8"))
    except Exception:
        prev = {}
    today = dt.date.today().isoformat()
    same_day = prev.get("generated") == today
    prev_keys = {t["k"] for t in prev.get("topics", [])}
    prev_new = {t["k"] for t in prev.get("topics", []) if t.get("n")}

    topics, stats = [], {}
    for area, label, aq in AREAS:
        res = esearch(f"({aq}) AND {SIGNAL} {LIMITS}", retmax=PER_AREA, sort="pub_date",
                      reldate=int(30.5 * MONTHS_BY_AREA.get(area, MONTHS)), datetype="pdat")
        ids = whitelisted(res.get("idlist", []))
        papers = efetch(ids) if ids else []
        groups: dict[tuple[str, str], dict] = {}
        unindexed = 0
        for p in papers:
            if not p["heads"]:
                unindexed += 1
                continue
            xs, ys, drug = split_xy(p, area)
            for x in xs:
                for y in ys:
                    xl = canon(x)[0]
                    if xl == y:
                        continue
                    g = groups.setdefault((xl, y), {"x": x, "drug": False, "papers": {}})
                    g["drug"] = g["drug"] or drug
                    g["papers"][p["p"]] = {"p": p["p"], "t": p["t"], "j": p["j"], "y": p["y"]}
        print(f"[{label}] 訊號論文 {res.get('count')} 篇，白名單期刊 {len(papers)} 篇（{unindexed} 篇尚無 MeSH），"
              f"拆出 {len(groups)} 組", flush=True)
        stats[area] = {"found": int(res.get("count", 0)), "kept": len(papers), "pairs": len(groups)}

        # 訊號論文多、越新的排前面；逐一查 TriNetX
        # 只有一篇訊號論文、暴露又不是藥物的組合多半是雜訊，不列
        cand = [kv for kv in groups.items() if len(kv[1]["papers"]) >= 2 or kv[1]["drug"]]
        ranked = sorted(cand, key=lambda kv: (-len(kv[1]["papers"]),
                                              -max(int(d["y"] or 0) for d in kv[1]["papers"].values()), kv[0]))
        kept = 0
        for (xl, y), g in ranked[:MAX_CHECKS]:
            if kept >= MAX_TOPICS:
                break
            xq, yq = term_query(g["x"]), term_query(y)
            n_tx = int(esearch(f"TriNetX[tiab] AND ({xq}) AND ({yq})", retmax=0)["count"])
            if n_tx > MAX_TRINETX:
                continue
            key = f"{area}|{xl}|{y}"
            docs = sorted(g["papers"].values(), key=lambda d: (d["y"], d["p"]), reverse=True)
            t = {"k": key, "area": area, "x": xl, "y": text_form(y), "drug": g["drug"],
                 "tx": n_tx, "n_sig": len(docs), "docs": docs[:5],
                 "q": f"({xq}) AND ({yq})"}
            if prev and ((key in prev_new) if same_day else (key not in prev_keys)):
                t["n"] = 1
            topics.append(t)
            print(f"  {xl} × {y}：訊號 {len(docs)}、TriNetX {n_tx}", flush=True)
            kept += 1

    data = {"generated": today, "months": MONTHS, "signal": SIGNAL,
            "new_since": (prev.get("new_since") if same_day else prev.get("generated")) or "",
            "areas": [{"id": a, "label": l, "months": MONTHS_BY_AREA.get(a, MONTHS)} for a, l, _ in AREAS], "stats": stats, "topics": topics}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"完成：{len(topics)} 個題目 → {OUT}")


if __name__ == "__main__":
    main()
