#!/usr/bin/env python3
"""
文獻缺口 — 自動找題目

和 update_debates.py（人工整理的固定題目）不同，這支程式完全自動：
  1. 到 PubMed 找急重症／毒藥物／GLP-1／lithium／失智症／藥物安全領域裡，標題或摘要出現
     「爭議、結果不一致、安全訊號、證據不足」字眼的近期論文（只留白名單期刊）。
  2. 用每篇論文的 MeSH 標目與副標目，拆出「暴露（藥物／處置）× 結果（疾病）」。
     同一批論文拆出的多個組合只留最貼近標題的一個。
  3. 查有沒有人用 TriNetX 做過（PubMed 標題摘要＋Europe PMC，後者含預印本）。
  4. 再數世代研究、隨機試驗、系統性回顧各有幾篇，判斷是哪一種缺口。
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
SCHEMA = 3           # 資料格式或選題規則大改時加一：那一次不標「本週新增」
PER_AREA = 4000      # 每個領域最多看幾篇訊號論文（先看期刊，白名單內才抓全文資料）
MAX_TOPICS = 30      # 每個領域最多列幾個題目
MAX_CHECKS = 60      # 每個領域最多查幾組（控制執行時間）
FEW_COHORTS = 3      # 世代研究不超過這個數，視為「幾乎沒人做」
MAX_TRINETX = 3      # TriNetX 論文超過這個數就不列（已經有人做了）

SATURATED = (100, 5)  # 世代研究與系統性回顧都超過這兩個數：研究已經很多，不算缺口
# 這兩個領域另外收的專科期刊（不在共用白名單內，但藥物安全訊號多半發表在這裡）
EXTRA_JOURNALS = {"tox": {"J Med Toxicol", "J Clin Psychopharmacol", "CNS Drugs", "Int J Neuropsychopharmacol"},
                  "drug": {"Expert Opin Drug Saf", "Eur J Clin Pharmacol", "J Clin Psychopharmacol", "CNS Drugs", "Drugs Aging",
                           "Pharmacotherapy", "Int J Neuropsychopharmacol", "J Clin Pharmacol"}}

# 什麼算「爭議訊號」
SIGNAL = ('(controversy[ti] OR controversies[ti] OR controversial[tiab] OR debate[ti] OR debated[tiab]'
          ' OR "pro-con"[ti] OR "conflicting results"[tiab] OR "conflicting evidence"[tiab] OR "conflicting data"[tiab]'
          ' OR "inconsistent results"[tiab] OR "inconsistent findings"[tiab] OR "mixed results"[tiab]'
          ' OR "remains unclear"[tiab] OR "remain unclear"[tiab] OR "remains uncertain"[tiab] OR "remain uncertain"[tiab]'
          ' OR "safety signal"[tiab] OR "safety signals"[tiab] OR disproportionality[tiab] OR pharmacovigilance[ti]'
          ' OR "safety concern"[tiab] OR "safety concerns"[tiab]'
          # 作者自己說證據不足（PubMed 的片語索引只收這幾種寫法）
          ' OR "knowledge gap"[tiab] OR "knowledge gaps"[tiab] OR "evidence gap"[tiab] OR "evidence gaps"[tiab]'
          ' OR "data are lacking"[tiab] OR "data are limited"[tiab] OR "little is known"[tiab]'
          # 系統性回顧自己評為證據確定性低
          ' OR "low certainty"[tiab] OR "very low certainty"[tiab])')
# 每篇訊號論文屬於哪一種訊號（在標題＋摘要上比對）
KINDS = [
    ("safety", re.compile(r"disproportionality|pharmacovigilance|FAERS|adverse event reporting|safety (?:signal|concern)", re.I)),
    ("conflict", re.compile(r"controvers|debate|conflicting|inconsistent|mixed results|pro-con", re.I)),
    ("gap", re.compile(r"remains? (?:unclear|uncertain|unknown)|(?:knowledge|evidence) gaps?|data are (?:lacking|limited)|little is known", re.I)),
    ("lowcert", re.compile(r"low[- ]certainty|certainty of (?:the )?(?:available )?evidence (?:was|is|were|remains) (?:very |generally |mostly )?low", re.I)),
]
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
    ("dementia", "失智症",
     '(dementia[majr] OR dementia[ti] OR alzheimer*[ti]) AND ("pharmaceutical preparations"[mh] OR "chemicals and drugs category"[mh])'
     ' AND ("risk factors"[mh] OR "cohort studies"[mh] OR risk[ti] OR incident[tiab] OR pharmacovigilance[tiab])'),
    ("drug", "藥物安全",
     '("drug interactions"[majr] OR "drug-related side effects and adverse reactions"[majr]'
     ' OR "adverse drug reaction reporting systems"[mh])'),
]

# TriNetX 不容易做的題目：頁面預設收起來，並寫出原因
HARD = [
    (re.compile(r"cardiac arrest|resuscitation", re.I), "急救過程的時間點與先後順序沒有編碼"),
    (re.compile(r"respiration, artificial|artificial respiration|ventilator weaning|oxygen inhalation|extracorporeal", re.I),
     "呼吸器與管路設定不在資料裡"),
    (re.compile(r"fluid therapy|parenteral nutrition|enteral nutrition|amino acids|crystalloid|diet", re.I), "輸液量與營養量記錄不完整"),
    (re.compile(r"antiven|snake|envenom|cadmium|arsen|mercury|\blead\b|organophosph|paraquat|fomepizole|hydroxocobalamin", re.I),
     "個案太少或暴露沒有可靠編碼"),
    (re.compile(r"neonat|preterm|premature|newborn|infant", re.I), "新生兒：母嬰資料無法連結、日齡不夠細"),
    (re.compile(r"pharmacokinetic|concentration|dose-|dosing|healthy volunteers|phase 1|polymorphism|genotype|mendelian", re.I),
     "需要濃度、劑量或基因資料"),
    (re.compile(r"xylazine|medetomidine|nitrous oxide|bromazolam|nitazene", re.I), "街頭或休閒使用沒有專屬代碼，暴露抓不完整"),
    (re.compile(r"malaria|ebola|cholera", re.I), "TriNetX 的醫院多在美國，這類病人很少"),
]
# 標題看得出是實驗室、模型或基因研究的，不是臨床上的缺口
LAB_RX = re.compile(r"\b(mice|mouse|murine|rats?|in vitro|neuronal|synaptic|mitochondri\w*|methylation|organoids?|iPSC|toxicology model|"
                    r"transcriptom\w*|proteom\w*|mendelian|network toxicology|molecular docking)\b", re.I)

# 可考慮的對照：同適應症、另一種藥。由上往下第一個符合的為準；只是設計起點
COMPARATORS = [
    (r"glucagon-like peptide|semaglutide|tirzepatide|liraglutide", "糖尿病用 SGLT2i；非糖尿病肥胖用其他減重藥"),
    (r"sodium-glucose|glucosides|gliflozin", "GLP-1RA 或 DPP-4i"),
    (r"^metformin", "DPP-4i 或 sulfonylurea（注意腎功能）"),
    (r"pioglitazone|thiazolidinedione", "DPP-4i 或 sulfonylurea"),
    (r"dipeptidyl", "SGLT2i 或 sulfonylurea"),
    (r"^lithium", "valproate、lamotrigine 或 quetiapine（同為雙相情緒障礙症）"),
    (r"quetiapine|olanzapine|clozapine|risperidone|haloperidol|antipsychotic", "同適應症的另一種抗精神病藥，例如 aripiprazole"),
    (r"serotonin uptake|antidepressi", "不同機轉的抗憂鬱藥，例如 SSRI 對 SNRI 或 mirtazapine"),
    (r"proton pump", "H2 blocker（例如 famotidine）"),
    (r"hydroxymethylglutaryl|statin", "另一種 statin；跟未用藥者比容易有健康使用者偏差"),
    (r"angiotensin receptor|sartan", "ACE inhibitor 或另一種 ARB"),
    (r"angiotensin-converting", "ARB"),
    (r"calcium channel|amlodipine|diltiazem|verapamil", "ARB 或 thiazide（同為高血壓）"),
    (r"factor xa|anticoagulant|warfarin|apixaban|rivaroxaban", "DOAC 對 warfarin，或 DOAC 之間互比（同適應症）"),
    (r"pregabalin|gabapentin", "pregabalin 對 gabapentin，或 duloxetine（同為神經痛）"),
    (r"denosumab", "zoledronic acid 或口服雙磷酸鹽"),
    (r"teriparatide|romosozumab|diphosphonate", "另一種骨鬆藥（注意骨折風險不同）"),
    (r"calcitonin gene-related", "onabotulinumtoxinA 或 topiramate（同為偏頭痛預防）"),
    (r"valproic|levetiracetam|carbamazepine|lamotrigine|phenytoin|anticonvulsant", "同適應症的另一種抗癲癇藥"),
    (r"tacrolimus|cyclosporine|calcineurin", "tacrolimus 對 cyclosporine（同一種移植）"),
    (r"checkpoint|taxoid|angiogenesis inhib|protein kinase inhib|antineoplastic", "同癌別、同期別的另一種標準治療"),
    (r"linezolid|daptomycin|vancomycin", "vancomycin、daptomycin 或 linezolid 互比（同感染部位）"),
    (r"etomidate|ketamine", "etomidate 對 ketamine（同為插管誘導）"),
    (r"methadone|buprenorphine", "methadone 對 buprenorphine（同為鴉片類使用疾患）"),
    (r"opioid|hydrocodone|oxycodone|tramadol|morphine|fentanyl", "另一種鴉片類，劑量與適應症相近者"),
    (r"histamine h1", "第一代對第二代抗組織胺"),
    (r"contracepti|progestin|estrogen", "另一種避孕方式或黃體素種類"),
    (r"celecoxib|cyclooxygenase|anti-inflammatory agents, non-steroidal|ibuprofen", "celecoxib 對 naproxen 或 ibuprofen"),
    (r"phenobarbital|benzodiazepine|lorazepam", "phenobarbital 對 benzodiazepine（同為戒斷治療）"),
]
# 藥物「類別」標目：同一批論文同時有單一藥物時，優先用單一藥物
CLASS_RX = re.compile(r"\b(agents?|antagonists?|agonists?|inhibitors?|drugs|preparations|hormones|compounds|derivatives|therapy|combinations?)\b", re.I)

COHORT = ('("cohort studies"[mh] OR cohort[tiab] OR retrospective[tiab] OR "case-control"[tiab] OR "propensity score"[tiab])'
          ' NOT (review[pt] OR "case reports"[pt])')
REVIEW = '(systematic[sb] OR "meta-analysis"[pt])'

# MeSH 副標目 → 這個標目在論文裡扮演的角色
X_QUAL = {"adverse effects", "therapeutic use", "administration & dosage", "poisoning", "toxicity"}
Y_QUAL = {"chemically induced", "etiology", "epidemiology", "prevention & control", "mortality",
          "drug therapy", "therapy", "complications", "diagnosis"}

# 把同類藥物併成一個暴露，查 TriNetX 時用對應的查詢式
CANON = [
    (re.compile(r"glucagon-like peptide|semaglutide|tirzepatide|liraglutide|dulaglutide|exenatide|incretin", re.I),
     "GLP-1 RA", GLP1.replace("[ti]", "[tiab]")),
    (re.compile(r"^lithium", re.I), "Lithium", "lithium[tiab]"),
    (re.compile(r"sodium-glucose transporter 2|^glucosides$|(?:empa|dapa|cana)gliflozin", re.I), "SGLT2 inhibitors",
     '"sodium-glucose transporter 2 inhibitors"[mh] OR SGLT2[tiab] OR empagliflozin[tiab] OR dapagliflozin[tiab] OR canagliflozin[tiab]'),
]
Y_CANON = [(re.compile(r"^dementia|^alzheimer", re.I), "Dementia", "dementia[mh] OR dementia[tiab] OR alzheimer*[tiab]")]
# 太籠統、當結果沒有意義的標目
Y_STOP = {
    "glp1": {"Diabetes Mellitus, Type 2", "Obesity", "Overweight", "Diabetes Mellitus", "Weight Loss", "Obesity, Morbid"},
    "lithium": {"Bipolar Disorder", "Mood Disorders", "Bipolar and Related Disorders"},
    "crit": {"Critical Illness", "Emergency Service, Hospital", "Critical Care", "Intensive Care Units"},
    "tox": {"Poisoning", "Drug Overdose"},
    "drug": {"Neoplasms", "Syndrome"},
}
# 失智症領域：治療失智症本身的藥不是「風險」題目
X_STOP = {"dementia": re.compile(r"cholinesterase|donepezil|memantine|galantamine|rivastigmine|antibodies|amyloid|nootropic|tau protein", re.I)}
ANY_STOP = {"Drug-Related Side Effects and Adverse Reactions", "Adverse Drug Reaction Reporting Systems",
            "Pharmacovigilance", "Hypoglycemic Agents", "Product Surveillance, Postmarketing", "Randomized Controlled Trials as Topic",
            "Practice Guidelines as Topic", "Research Design", "Hospital Mortality", "Treatment Outcome", "Risk Factors",
            "Drug Interactions", "Drug Monitoring", "Polypharmacy", "Pharmaceutical Preparations", "Prescription Drugs",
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
            title = "".join(a.find("ArticleTitle").itertext())
            text = title + " " + " ".join("".join(x.itertext()) for x in a.iter("AbstractText"))
            out.append({
                "p": mc.findtext("PMID"),
                "kinds": [k for k, rx in KINDS if rx.search(text)],
                "text": text,
                "human": any(h["d"] == "Humans" for h in heads),
                "t": "".join(a.find("ArticleTitle").itertext()).strip().rstrip("."),
                "j": mc.findtext("MedlineJournalInfo/MedlineTA") or "",
                "y": year,
                "chem": {(c.findtext("NameOfSubstance") or "").lower() for c in mc.iter("Chemical")},
                "heads": heads,
            })
    return out


def whitelisted(ids: list[str], extra: frozenset | set = frozenset()) -> list[str]:
    """用 esummary 先看期刊，只留白名單期刊的 PMID（比直接抓全部 XML 輕得多）。"""
    keep = []
    for i in range(0, len(ids), 300):
        p = {"db": "pubmed", "id": ",".join(ids[i:i + 300]), "retmode": "json", "tool": "trinetx-radar",
             "email": "noreply@example.com"}
        r = json.loads(http(EUTILS + "esummary.fcgi", urllib.parse.urlencode(p).encode()))["result"]
        keep += [pid for pid in r.get("uids", []) if journal_tier(r[pid].get("source", "")) > 0 or r[pid].get("source") in extra]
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
    for rx, _, yq in Y_CANON:
        if rx.search(name):
            return yq
    return f'"{name}"[mh] OR "{text_form(name)}"[tiab]'


def in_title(name: str, title: str) -> bool:
    """標目的主要字根有沒有出現在標題（用來挑最貼近論文主題的組合）。"""
    t = title.lower()
    if canon(name)[1]:
        return any(rx.search(title) for rx, label, _ in CANON if label == canon(name)[0])
    words = [w for w in re.findall(r"[a-z]{5,}", name.lower())
             if w not in {"agents", "disease", "diseases", "disorder", "disorders", "syndrome", "acute", "chronic", "inhibitors", "pegol", "sodium", "chloride"}]
    return any(w[:7] in t for w in words)


def count(term: str, years: int = 0) -> int:
    extra = {"reldate": 365 * years, "datetype": "pdat"} if years else {}
    return int(esearch(term, retmax=0, **extra)["count"])


def epmc_trinetx(x: str, y: str) -> int | None:
    """Europe PMC：全文提到 TriNetX、標題或摘要同時有暴露與結果（含預印本）。查不到就回 None，不中斷。"""
    def clause(name: str) -> str:
        if canon(name)[0] == "GLP-1 RA":
            words = ["GLP-1", "semaglutide", "tirzepatide", "liraglutide"]
        elif canon(name)[0] == "SGLT2 inhibitors":
            words = ["SGLT2", "empagliflozin", "dapagliflozin"]
        elif Y_CANON[0][0].search(name):
            words = ["dementia", "Alzheimer"]
        else:
            words = [text_form(name)]
        return "(" + " OR ".join(f'TITLE:"{w}" OR ABSTRACT:"{w}"' for w in words) + ")"
    q = urllib.parse.urlencode({"query": f'"TriNetX" AND {clause(x)} AND {clause(y)}', "format": "json", "pageSize": 1})
    try:
        with urllib.request.urlopen("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + q, timeout=30) as r:
            return int(json.loads(r.read())["hitCount"])
    except Exception as exc:
        print(f"  Europe PMC 略過（{exc}）", file=sys.stderr)
        return None


def hard_reason(x: str, y: str, docs: list[dict]) -> str:
    for rx, why in HARD:
        if rx.search(x) or rx.search(y) or all(rx.search(d["t"]) for d in docs):
            return why
    return ""


# 人工查核：程式列為缺口，但查證後已有大型世代研究的組合（PMID、說明、查核日期）
# 鍵是「暴露|結果」，與 data/emerging.json 裡 k 欄位去掉領域後相同
REVIEWED = {
    "SGLT2 inhibitors|Death, Sudden, Cardiac": ("43194762", "北歐三國模擬試驗，對照 DPP-4i", "2026-12-30"),
    "Phosphodiesterase 5 Inhibitors|Hearing Loss": ("29512263", "美國保險資料世代，37 萬名使用者", "2026-12-30"),
    "Histamine H1 Antagonists|Dementia": ("42250644", "TriNetX 模擬試驗", "2026-12-30"),
    "Telmisartan|Dementia": ("41686713", "世代研究，對照其他 ARB 與 ACEI", "2026-12-30"),
    "Quetiapine Fumarate|Diabetic Ketoacidosis": ("24581419", "加拿大與英國世代，72 萬人", "2026-12-30"),
    "Hydrocodone|Opiate Overdose": ("41316177", "美國保險資料世代，SSRI 之間互比", "2026-12-30"),
    "GLP-1 RA|Taste Disorders": ("42348217", "TriNetX 世代研究", "2026-12-30"),
    "GLP-1 RA|Wet Macular Degeneration": ("40471562", "加拿大安大略省世代", "2026-12-30"),
    "GLP-1 RA|Intestinal Obstruction": ("42572004", "日本保險資料世代，對照 SGLT2i", "2026-12-30"),
    "Angiotensin Receptor Antagonists|Chemical and Drug Induced Liver Injury": ("38512445", "世代研究", "2026-12-30"),
    "Celecoxib|Central Nervous System Diseases": ("36063443", "中風已有多篇世代研究，NSAID 之間互比", "2026-12-30"),
    "Flumazenil|Coma": ("42154489", "傾向分數配對世代", "2026-12-30"),
    "Antidepressive Agents|Death, Sudden, Cardiac": ("41825582", "全國世代研究，依使用年數與藥物類別分析", "2026-12-30"),
    "Progestins|Meningioma": ("42390859", "丹麥全國巢式病例對照，300 萬名女性，逐一比較各種黃體素", "2026-12-30"),
    "Pioglitazone|Urinary Bladder Neoplasms": ("27530399", "歐洲四國配對世代，另有美國 Medicare 世代，兩者結論不同", "2026-12-30"),
    "Contraceptives, Oral, Combined|Venous Thromboembolism": ("43132308", "全國世代研究，含天然雌激素與單純黃體素製劑", "2026-12-30"),
    "Proton Pump Inhibitors|Dementia": ("37795826", "丹麥全國世代，198 萬人", "2026-12-30"),
    "Calcium Channel Blockers|Dementia": ("43164088", "英國世代研究，比較能否通過血腦障壁的 DHP 類", "2026-12-30"),
    "Hydroxymethylglutaryl-CoA Reductase Inhibitors|Dementia": ("43050640", "美國退伍軍人模擬試驗，估計 10 年風險", "2026-12-30"),
    "Azithromycin|Pyloric Stenosis, Hypertrophic": ("25687145", "美國軍方醫療資料世代，107 萬名兒童", "2026-12-30"),
    "GLP-1 RA|Biliary Tract Diseases": ("42247589", "TriNetX 世代研究，第 2 型糖尿病", "2026-12-30"),
    "GLP-1 RA|Breast Neoplasms": ("43226450", "丹麥全國模擬試驗，對照 DPP-4i，看乳癌發生率", "2026-12-30"),
    "Metronidazole|Central Nervous System Diseases": ("32303736", "加拿大安大略省巢式病例對照，對照 clindamycin", "2026-12-30"),
    "Methadone|Opiate Overdose": ("42640642", "加拿大安大略省模擬試驗，對照 buprenorphine-naloxone", "2026-12-30"),
    "Antipsychotic Agents|Neuroleptic Malignant Syndrome": ("33010024", "香港全人口資料，29.8 萬名使用者，算發生率並做病例交叉分析", "2026-12-30"),
    "Antipsychotic Agents|Pulmonary Embolism": ("25195779", "英國 CPRD 巢式病例對照，看靜脈血栓栓塞", "2026-12-30"),
    "Antipsychotic Agents|Death, Sudden, Cardiac": ("39244895", "台灣健保病例對照，思覺失調症病人，比較口服與長效針劑", "2026-12-30"),
    "Amiodarone|Lung Diseases": ("37939798", "以色列全國配對世代，心房顫動病人", "2026-12-30"),
    "Central Nervous System Stimulants|Psychoses, Substance-Induced": ("30893533", "配對世代，22 萬名 ADHD 病人，methylphenidate 對照 amphetamine", "2026-12-30"),
    "GLP-1 RA|Diabetes Mellitus, Type 1": ("41857198", "美國全國病歷資料模擬試驗，17 萬名第 1 型糖尿病人，看心腎結果", "2026-12-30"),
    "GLP-1 RA|Kidney Failure, Chronic": ("42669711", "TriNetX 模擬試驗，透析病人合併心衰竭，對照 DPP-4i", "2026-12-30"),
    "GLP-1 RA|Anxiety Disorders": ("41592697", "TriNetX 世代研究，對照 DPP-4i、SU 與 SGLT2i", "2026-12-30"),
    "GLP-1 RA|Neoplasm Recurrence, Local": ("42113513", "TriNetX 世代研究，只做乳癌；其他癌別要另外查", "2026-12-30"),
    "GLP-1 RA|Pregnancy Outcome": ("42258827", "美國保險資料模擬試驗，早孕期續用對照停用；畸形的估計仍不精確", "2026-12-30"),
    "Angiotensin Receptor Antagonists|Angioedema": ("23147456", "美國世代研究，ACEI、ARB、aliskiren 對照乙型阻斷劑", "2026-12-30"),
    "Atorvastatin|Acute Kidney Injury": ("23511950", "加拿大、英國、美國共 9 個資料庫，207 萬人，高強度對照低強度 statin", "2026-12-30"),
    "Fludrocortisone|Shock, Septic": ("36972033", "美國世代研究，8.8 萬名敗血性休克病人，加用對照單用 hydrocortisone", "2026-12-30"),
    "Etomidate|Rapid Sequence Induction and Intubation": ("41396604", "巴西 18 家急診模擬試驗，對照 ketamine", "2026-12-30"),
    "Cefazolin|Staphylococcal Infections": ("42725960", "TriNetX 配對世代，菌血症，對照抗葡萄球菌 penicillin", "2026-12-30"),
    "Prolyl-Hydroxylase Inhibitors|Cardiovascular Diseases": ("42666150", "日本保險資料，3.8 萬名腎病合併心衰竭病人，對照 ESA", "2026-12-30"),
    "Calcitonin Gene-Related Peptide Receptor Antagonists|Hypertension": ("40033803", "美國保險資料世代，erenumab 對照其他單株抗體、口服藥與肉毒桿菌；沒有涵蓋口服 gepant", "2026-12-30"),
    "Levetiracetam|Drug Eruptions": ("33188522", "韓國全國保險資料，比較 7 種抗癲癇藥的嚴重皮膚反應發生率", "2026-12-30"),
}


def comparator(x: str) -> str:
    return next((why for rx, why in COMPARATORS if re.search(rx, x, re.I)), "")


def gap_type(kinds: dict, cohorts: int, reviews: int) -> str:
    """signal＝有安全訊號、世代研究少；blank＝幾乎沒有世代研究；nosr＝有研究沒回顧；lowcert＝有回顧但自評證據確定性低；mixed＝有回顧仍有爭議。"""
    if cohorts <= FEW_COHORTS:
        return "signal" if kinds.get("safety") else "blank"
    return "nosr" if reviews == 0 else "lowcert" if kinds.get("lowcert") else "mixed"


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
            elif h["q"] & (Y_QUAL if area != "drug" else Y_QUAL - {"drug therapy", "therapy"}) and d not in Y_STOP.get(area, ()):
                ys.append(d)
        if xs and ys:
            break
    if area == "dementia":            # 結果固定是失智症，暴露必須是藥物
        stop = X_STOP["dementia"]
        xs = [x for x in xs if x.lower() in paper["chem"] or CLASS_RX.search(x) or canon(x)[1]]
        xs = [x for x in xs if not stop.search(x)]
        ys = ["Dementia"]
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
    comparable = prev.get("schema") == SCHEMA      # 規則改版後第一次跑，不把全部都標成新增
    first_seen = {t["k"]: t.get("f", "") for t in prev.get("topics", [])} if comparable else {}

    only = set(sys.argv[1:])                       # 例：python update_emerging.py drug tox（只重跑這幾區，其餘沿用）
    topics, stats, used = [], {}, set()
    for area, label, aq in AREAS:
        if only and area not in only:
            keep = [t for t in prev.get("topics", []) if t["area"] == area]
            topics += [t for t in keep if not (t["co"] > SATURATED[0] and t["sr"] > SATURATED[1])]
            used |= {(t["k"].split("|")[1], t["k"].split("|")[2]) for t in keep}
            stats[area] = prev.get("stats", {}).get(area, {})
            continue
        res = esearch(f"({aq}) AND {SIGNAL} {LIMITS}", retmax=PER_AREA, sort="pub_date",
                      reldate=int(30.5 * MONTHS_BY_AREA.get(area, MONTHS)), datetype="pdat")
        ids = whitelisted(res.get("idlist", []), EXTRA_JOURNALS.get(area, set()))
        papers = efetch(ids) if ids else []
        groups: dict[tuple[str, str], dict] = {}
        for p in papers:
            if not p["human"] or LAB_RX.search(p["t"]):   # 尚無 MeSH，或細胞／動物／模型研究
                continue
            xs, ys, drug = split_xy(p, area)
            for x in xs:
                for y in ys:
                    xl = canon(x)[0]
                    if xl == y or (xl, y) in used:
                        continue
                    # 單一藥物的標目若在標題摘要都找不到，多半是標目對應錯誤
                    if area not in ("glp1", "lithium") and not CLASS_RX.search(x) and not in_title(x, p["text"]):
                        continue
                    g = groups.setdefault((xl, y), {"x": x, "drug": False, "papers": {}, "kinds": {}})
                    g["drug"] = g["drug"] or drug
                    g["papers"][p["p"]] = {"p": p["p"], "t": p["t"], "j": p["j"], "y": p["y"]}
                    for k in p["kinds"]:
                        g["kinds"][k] = g["kinds"].get(k, 0) + 1

        # 同一批論文拆出的多個組合，只留最貼近標題、最具體的一個
        def fit(kv) -> float:
            (xl, y), g = kv
            titles = [d["t"] for d in g["papers"].values()]
            return (2 * sum(in_title(g["x"], t) for t in titles) / len(titles)
                    + 2 * sum(in_title(y, t) for t in titles) / len(titles) - 0.5 * bool(CLASS_RX.search(xl)))
        best: dict[frozenset, tuple] = {}
        for kv in groups.items():
            key = frozenset(kv[1]["papers"])
            if key not in best or fit(kv) > fit(best[key]):
                best[key] = kv
        # 只有一篇訊號論文時，暴露要是藥物，而且標題至少對得上一邊，否則多半是雜訊
        cand = [kv for kv in best.values() if len(kv[1]["papers"]) >= 2 or (kv[1]["drug"] and fit(kv) >= 1.5)]

        def pre(kv) -> float:
            docs = list(kv[1]["papers"].values())
            return (2 * min(len(docs), 4) + fit(kv) + any(journal_tier(d["j"]) == 1 for d in docs)
                    + (max(int(d["y"] or 0) for d in docs) >= dt.date.today().year)
                    + 2 * bool(kv[1]["kinds"].get("safety")) - 4 * bool(hard_reason(kv[1]["x"], kv[0][1], docs)))
        cand.sort(key=lambda kv: (-pre(kv), kv[0]))
        print(f"[{label}] 訊號論文 {res.get('count')} 篇，白名單期刊 {len(papers)} 篇，"
              f"拆出 {len(groups)} 組，合併後 {len(cand)} 組", flush=True)

        found = []
        done = full = 0
        for (xl, y), g in cand[:MAX_CHECKS]:
            xq, yq = term_query(g["x"]), term_query(y)
            both = f"({xq}) AND ({yq})"
            n_tx = count(f"TriNetX[tiab] AND {both}")
            if n_tx > MAX_TRINETX:
                done += 1
                continue
            n_ft = epmc_trinetx(g["x"], y)
            if n_ft is not None and n_ft > 2 * MAX_TRINETX:
                done += 1
                continue
            n_co = count(f"{both} AND {COHORT}", 10)
            n_rct = count(f'{both} AND "randomized controlled trial"[pt]', 10)
            n_sr = count(f"{both} AND {REVIEW}", 5)
            if n_co > SATURATED[0] and n_sr > SATURATED[1]:
                full += 1
                continue
            docs = sorted(g["papers"].values(), key=lambda d: (d["y"], d["p"]), reverse=True)
            why = hard_reason(g["x"], y, docs)
            gap = gap_type(g["kinds"], n_co, n_sr)
            score = (pre(((xl, y), g)) + {"signal": 4, "blank": 3, "nosr": 2, "lowcert": 2, "mixed": 0}[gap]
                     + 2 * (n_tx == 0 and not n_ft))
            key = f"{area}|{xl}|{y}"
            seen = first_seen.get(key) or today
            t = {"k": key, "area": area, "x": xl, "y": text_form(y), "drug": g["drug"], "tx": n_tx, "ft": n_ft,
                 "n_sig": len(docs), "kinds": g["kinds"], "co": n_co, "rct": n_rct, "sr": n_sr, "gap": gap,
                 "score": round(score, 1), "f": seen, "docs": docs[:5], "q": both}
            if comparator(g["x"]):
                t["cmp"] = comparator(g["x"])
            if f"{xl}|{y}" in REVIEWED:
                rp, rw, rd = REVIEWED[f"{xl}|{y}"]
                t["done"] = {"p": rp, "w": rw, "d": rd}
                t["score"] = round(score - 6, 1)
            if why:
                t["hard"] = why
            if comparable and seen == today:
                t["n"] = 1
            found.append(t)
            print(f"  {xl} × {y}：訊號 {len(docs)}、TriNetX {n_tx}/{n_ft}、世代 {n_co}、RCT {n_rct}、回顧 {n_sr} → {gap}"
                  + (f"（{why}）" if why else ""), flush=True)
        found.sort(key=lambda t: (-t["score"], t["k"]))
        topics += found[:MAX_TOPICS]
        used |= set(groups)                        # 同一組合不在後面的領域重複出現
        stats[area] = {"found": int(res.get("count", 0)), "kept": len(papers), "pairs": len(cand),
                       "checked": min(len(cand), MAX_CHECKS), "done": done, "full": full}

    data = {"schema": SCHEMA, "generated": today, "months": MONTHS, "signal": SIGNAL,
            "new_since": ((prev.get("new_since") if prev.get("generated") == today else prev.get("generated")) or "") if comparable else "",
            "areas": [{"id": a, "label": l, "months": MONTHS_BY_AREA.get(a, MONTHS)} for a, l, _ in AREAS],
            "stats": stats, "topics": topics}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"完成：{len(topics)} 個題目 → {OUT}")


if __name__ == "__main__":
    main()
