#!/usr/bin/env python3
"""
TriNetX 研究雷達 — 資料更新程式

從 PubMed（標題摘要）與 Europe PMC（全文方法段）抓最近 365 天所有 TriNetX 論文，
只保留「高分與經典期刊」白名單內的論文，依暴露／結果／方法分類，
算出題目空格與熱度變化，寫成 data/radar.json 給 13-radar.html 讀取。

只用 Python 標準函式庫。由 .github/workflows/radar.yml 每週執行，也可手動：
    python scripts/update_radar.py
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
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "radar.json"
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
WINDOW_DAYS = 365
RECENT_DAYS = 90
TOOL = {"tool": "trinetx-radar", "email": "noreply@example.com"}

# ---------------------------------------------------------------- 期刊分級
# 以 MEDLINE 期刊縮寫（MedlineTA）比對。tier 1 = 旗艦與高分；tier 2 = 各專科經典期刊。
TIER1 = {
    "N Engl J Med", "Lancet", "JAMA", "BMJ", "Nat Med", "Ann Intern Med", "PLoS Med",
    "Nat Commun", "Nat Aging", "Nat Metab", "Cell Rep Med", "EClinicalMedicine",
    "Circulation", "Eur Heart J", "J Am Coll Cardiol", "Ann Oncol", "J Clin Oncol",
    "Gut", "Gastroenterology", "Hepatology", "J Hepatol", "Diabetes Care",
    "Am J Respir Crit Care Med", "Ann Rheum Dis", "Blood", "Neurology", "Brain",
    "Alzheimers Dement", "Mol Psychiatry", "World Psychiatry", "Am J Psychiatry",
    "Intensive Care Med", "Kidney Int", "J Am Soc Nephrol", "J Natl Cancer Inst",
}
TIER1_PREFIX = ("JAMA ", "Lancet ")

TIER2 = {
    # 內分泌、代謝
    "Diabetes Obes Metab", "Diabetologia", "Diabetes", "J Clin Endocrinol Metab",
    "Obesity (Silver Spring)", "Int J Obes (Lond)", "Thyroid", "Eur J Endocrinol",
    "Cardiovasc Diabetol", "J Bone Miner Res", "Osteoporos Int", "Am J Clin Nutr",
    # 心血管
    "Heart", "Eur J Heart Fail", "J Am Heart Assoc", "Am J Cardiol", "Heart Rhythm",
    "Europace", "Hypertension", "Stroke", "J Thromb Haemost", "Eur J Prev Cardiol",
    # 腸胃肝膽
    "Am J Gastroenterol", "Clin Gastroenterol Hepatol", "Aliment Pharmacol Ther",
    "Inflamm Bowel Dis", "J Crohns Colitis", "Gastrointest Endosc", "Liver Int",
    # 腎臟、泌尿、移植
    "Am J Kidney Dis", "Clin J Am Soc Nephrol", "Nephrol Dial Transplant",
    "J Urol", "Eur Urol", "Am J Transplant", "Transplantation",
    # 胸腔、重症、急診、毒物
    "Chest", "Thorax", "Eur Respir J", "Crit Care Med", "Crit Care",
    "Ann Emerg Med", "Acad Emerg Med", "Resuscitation", "Emerg Med J",
    "Am J Emerg Med", "Clin Toxicol (Phila)",
    # 神經
    "Ann Neurol", "Epilepsia", "Mov Disord", "J Neurol Neurosurg Psychiatry",
    "Mult Scler", "Headache", "Cephalalgia", "Pain", "Sleep", "Neuro Oncol",
    # 精神、成癮
    "Biol Psychiatry", "Psychol Med", "Br J Psychiatry", "J Clin Psychiatry",
    "Neuropsychopharmacology", "Schizophr Bull", "Bipolar Disord",
    "Acta Psychiatr Scand", "J Affect Disord", "Addiction", "Drug Alcohol Depend",
    "J Am Acad Child Adolesc Psychiatry",
    # 風濕、皮膚、過敏
    "Arthritis Rheumatol", "Rheumatology (Oxford)", "J Am Acad Dermatol",
    "Br J Dermatol", "J Invest Dermatol", "J Allergy Clin Immunol",
    "J Allergy Clin Immunol Pract", "Allergy",
    # 眼、耳鼻喉
    "Ophthalmology", "Am J Ophthalmol", "Br J Ophthalmol", "Retina",
    "Otolaryngol Head Neck Surg", "Laryngoscope",
    # 婦產、兒科、老年
    "Obstet Gynecol", "Am J Obstet Gynecol", "BJOG", "Fertil Steril", "Hum Reprod",
    "Menopause", "Gynecol Oncol", "Pediatrics", "J Pediatr", "Age Ageing",
    "J Am Geriatr Soc", "Aging Cell",
    # 感染
    "Clin Infect Dis", "J Infect Dis", "Clin Microbiol Infect", "AIDS",
    # 腫瘤、血液
    "Cancer", "Br J Cancer", "Eur J Cancer", "Int J Cancer", "J Thorac Oncol",
    "Am J Hematol", "Haematologica", "Br J Haematol",
    # 外科、骨科、麻醉
    "Ann Surg", "Br J Surg", "J Bone Joint Surg Am", "Bone Joint J",
    "Clin Orthop Relat Res", "J Arthroplasty", "Am J Sports Med", "Arthroscopy",
    "J Shoulder Elbow Surg", "Spine (Phila Pa 1976)", "Spine J", "J Vasc Surg",
    "Ann Thorac Surg", "J Thorac Cardiovasc Surg", "Plast Reconstr Surg",
    "Anesthesiology", "Br J Anaesth", "Anesth Analg",
    # 一般內科、流病、藥物流病
    "Mayo Clin Proc", "Am J Med", "J Intern Med", "CMAJ", "J Gen Intern Med",
    "J Hosp Med", "Am J Prev Med", "BMC Med", "Am J Epidemiol", "Int J Epidemiol",
    "Epidemiology", "Pharmacoepidemiol Drug Saf", "Clin Pharmacol Ther",
    "Drug Saf", "Br J Clin Pharmacol", "Value Health",
    # 其他歷史悠久的學會／專科期刊
    "Diabetes Res Clin Pract", "Dig Dis Sci", "J Clin Gastroenterol", "Urology",
    "Injury", "J Am Acad Orthop Surg", "Catheter Cardiovasc Interv",
    "AJNR Am J Neuroradiol",
}
TIER2_PREFIX = ("JACC ", "Circ ")

# 明確排除：mega journal（以量取勝、不以新穎性篩選）與出版模式有爭議的出版社旗下期刊。
# 這是「不拿來當方法學範本」的清單，不是對個別論文品質的判定。
EXCLUDE = {
    "Cureus", "Sci Rep", "PLoS One", "Medicine (Baltimore)", "Heliyon", "BMJ Open",
    "PeerJ", "Ann Med Surg (Lond)", "J Clin Med", "Int J Mol Sci", "Nutrients",
    "Biomedicines", "Viruses", "Pathogens", "Microorganisms", "Curr Oncol",
    "Int J Environ Res Public Health", "Brain Sci", "J Pers Med", "Diseases",
    "Clin Pract", "J Cardiovasc Dev Dis", "Biomolecules", "Cells", "Metabolites",
    "Am J Transl Res", "Eur Rev Med Pharmacol Sci", "Oncotarget", "Aging (Albany NY)",
    "Int J Gen Med", "Clin Ophthalmol", "J Multidiscip Healthc",
    "Ther Clin Risk Manag", "Clin Cosmet Investig Dermatol",
    "Diabetes Metab Syndr Obes", "Int J Womens Health", "Neuropsychiatr Dis Treat",
    "Risk Manag Healthc Policy", "Cancer Manag Res", "J Pain Res", "Clin Interv Aging",
    "Drug Des Devel Ther", "Infect Drug Resist", "Int J Chron Obstruct Pulmon Dis",
    "J Inflamm Res", "Vasc Health Risk Manag",
}
EXCLUDE_RE = re.compile(r"\(Basel\)|^Front |\(Kaunas\)")


def journal_tier(ta: str) -> int:
    """1/2 = 白名單；-1 = 明確排除；0 = 未列入白名單。"""
    if ta in EXCLUDE or EXCLUDE_RE.search(ta):
        return -1
    if ta in TIER1 or ta.startswith(TIER1_PREFIX):
        return 1
    if ta in TIER2 or ta.startswith(TIER2_PREFIX):
        return 2
    return 0


# ---------------------------------------------------------------- 分類字典
# (id, 顯示名稱, 比對標題的 regex, PubMed 查詢片段)
EXPOSURES = [
    ("glp1", "GLP-1RA／tirzepatide", r"glp-?1|glucagon-like|semaglutide|tirzepatide|liraglutide|dulaglutide|incretin",
     "GLP-1 OR semaglutide OR tirzepatide OR liraglutide OR dulaglutide"),
    ("sglt2", "SGLT2 抑制劑", r"sglt-?2|sodium-glucose|gliflozin", "SGLT2 OR \"sodium-glucose\""),
    ("metformin", "Metformin", r"metformin", "metformin"),
    ("dpp4", "DPP-4 抑制劑", r"dpp-?4|dipeptidyl|gliptin", "DPP-4 OR dipeptidyl"),
    ("statin", "Statin／降脂藥", r"statin|pcsk9|lipid-lowering|ezetimibe", "statin OR PCSK9"),
    ("bariatric", "減重手術", r"bariatric|gastric bypass|sleeve gastrectomy|metabolic surgery", "bariatric OR \"gastric bypass\""),
    ("anticoag", "抗凝血／抗血小板", r"anticoagul|doac|apixaban|rivaroxaban|warfarin|antiplatelet|aspirin", "anticoagulant OR DOAC OR warfarin OR aspirin"),
    ("ici", "免疫檢查點抑制劑", r"checkpoint inhibitor|pembrolizumab|nivolumab|immunotherapy", "\"checkpoint inhibitor\" OR pembrolizumab OR nivolumab"),
    ("biologic", "生物製劑／JAK", r"biologic|dupilumab|jak inhibitor|tnf|adalimumab|upadacitinib|interleukin|il-\d+", "biologic OR dupilumab OR \"JAK inhibitor\" OR TNF"),
    ("vaccine", "疫苗", r"vaccin", "vaccine OR vaccination"),
    ("covid", "COVID-19 感染", r"covid|sars-cov-2", "COVID-19 OR SARS-CoV-2"),
    ("psych", "精神科用藥", r"antidepress|ssri|antipsychotic|lithium|valproate|ketamine|stimulant|methylphenidate|adhd medic", "antidepressant OR antipsychotic OR lithium OR ketamine OR stimulant"),
    ("opioid", "鴉片類／成癮治療藥", r"opioid|fentanyl|buprenorphine|methadone|naltrexone|naloxone|heroin",
     "opioid OR fentanyl OR buprenorphine OR methadone OR naltrexone OR naloxone", True),
    ("alcohol", "酒精／菸品", r"alcohol|nicotine|tobacco|smok|vaping|e-cigarette",
     "alcohol OR nicotine OR tobacco OR smoking OR vaping", True),
    ("illicit", "大麻／興奮劑／迷幻藥", r"cannab|marijuana|cocaine|methamphetamine|amphetamine use|psilocybin|psychedelic|kratom|xylazine|hallucinogen|mdma",
     "cannabis OR cocaine OR methamphetamine OR psilocybin OR psychedelic OR kratom OR xylazine", True),
    ("sedative", "鎮靜安眠／gabapentinoid", r"benzodiazepine|gabapentin|pregabalin|zolpidem|z-drug|sedative|hypnotic|barbiturate",
     "benzodiazepine OR gabapentin OR pregabalin OR zolpidem OR sedative", True),
    ("analgesic", "Acetaminophen／NSAID", r"acetaminophen|paracetamol|nsaid|non-?steroidal anti|ibuprofen|ketorolac",
     "acetaminophen OR paracetamol OR NSAID OR ibuprofen", True),
    ("antidote", "解毒劑／中毒處置", r"antidote|acetylcysteine|fomepizole|activated charcoal|flumazenil|hyperbaric|digoxin immune|lipid emulsion|hemodialysis for|chelat|physostigmine|antiven",
     "antidote OR acetylcysteine OR fomepizole OR \"activated charcoal\" OR flumazenil OR \"hyperbaric oxygen\" OR antivenom", True),
    ("environ", "環境／化學暴露", r"carbon monoxide|heat ?stroke|heat-related|hypothermia|envenom|snake ?bite|pesticide|organophosph|\blead\b exposure|heavy metal|air pollution|wildfire|smoke inhalation|caustic|hydrocarbon|mushroom",
     "\"carbon monoxide\" OR \"heat stroke\" OR envenomation OR pesticide OR organophosphate OR \"heavy metal\" OR wildfire OR \"air pollution\"", True),
    ("emproc", "急救／急診處置", r"intubat|resuscitat|tranexamic|thromboly|alteplase|tenecteplase|transfusion|vasopressor|ecmo|extracorporeal|prehospital|emergency medical services|procedural sedation|rapid sequence",
     "intubation OR resuscitation OR \"tranexamic acid\" OR thrombolysis OR transfusion OR vasopressor OR ECMO OR prehospital", True),
    ("ppi", "PPI／制酸劑", r"proton pump|\bppi", "\"proton pump inhibitor\""),
    ("hormone", "荷爾蒙治療", r"testosterone|estrogen|hormone (replacement )?therap|contracept|menopausal hormone", "testosterone OR estrogen OR \"hormone therapy\" OR contraceptive"),
    ("bone", "骨鬆藥物", r"bisphosphonate|denosumab|osteoporosis (medication|treatment)|romosozumab", "bisphosphonate OR denosumab"),
    ("antibiotic", "抗生素／抗病毒", r"antibiotic|fluoroquinolone|antiviral|paxlovid|nirmatrelvir", "antibiotic OR fluoroquinolone OR antiviral"),
    ("steroid", "類固醇", r"corticosteroid|glucocorticoid|steroid inject", "corticosteroid OR glucocorticoid"),
    ("mra", "MRA／finerenone", r"finerenone|mineralocorticoid|spironolactone", "finerenone OR mineralocorticoid OR spironolactone"),
    ("supplement", "維生素／補充品", r"vitamin|supplement", "vitamin OR supplementation"),
]

OUTCOMES = [
    ("cv", "心血管", r"cardiovascular|mace\b|myocardial|heart failure|atrial fibrillation|stroke|coronary|cardiac", "cardiovascular OR \"heart failure\" OR stroke OR \"myocardial infarction\""),
    ("kidney", "腎臟", r"kidney|renal|dialysis|nephro", "kidney OR renal OR dialysis"),
    ("cancer", "癌症", r"cancer|carcinoma|malignan|neoplas|lymphoma|melanoma|myeloma|tumou?r", "cancer OR malignancy OR neoplasm"),
    ("neuro", "失智／神經退化", r"dementia|alzheimer|parkinson|neurodegenerat|cognitive", "dementia OR Alzheimer OR Parkinson OR cognitive"),
    ("delirium", "譫妄", r"delirium", "delirium"),
    ("psych", "精神疾病／自殺", r"depress|suicid|anxiety|psychiatric|psychosis|bipolar|schizophren|mental", "depression OR suicide OR anxiety OR psychosis"),
    ("sud", "物質使用疾患", r"use disorder|substance use|addiction|relapse", "\"use disorder\" OR \"substance use\""),
    ("tox", "中毒／藥物過量", r"poison|overdose|toxicity|intoxicat|self-harm|adverse drug|drug-induced|serotonin syndrome|withdrawal|nephrotox|hepatotox|cardiotox|neurotox",
     "poisoning OR overdose OR toxicity OR \"self-harm\" OR \"adverse drug\" OR withdrawal", True),
    ("edvisit", "急診就醫／住院", r"emergency department|emergency room|\bed visit|emergency visit|hospitali[sz]ation|readmission|health ?care utili[sz]ation",
     "\"emergency department\" OR hospitalization OR readmission", True),
    ("critical", "重症／插管／心跳停止", r"intensive care|\bicu\b|mechanical ventilation|intubation|cardiac arrest|\bshock\b|critical illness|critically ill",
     "\"intensive care\" OR \"mechanical ventilation\" OR \"cardiac arrest\" OR shock", True),
    ("aki", "急性腎損傷／電解質", r"acute kidney injury|\baki\b|hyponatr|hyperkal|hypokal|rhabdomyol|electrolyte|acidosis",
     "\"acute kidney injury\" OR hyponatremia OR hyperkalemia OR rhabdomyolysis OR acidosis", True),
    ("aspiration", "吸入性肺炎／呼吸衰竭", r"aspiration|respiratory failure|\bards\b|respiratory depression",
     "aspiration OR \"respiratory failure\" OR ARDS", True),
    ("arrhythmia", "心律不整／QT 延長", r"arrhythmi|qt prolong|\bqtc?\b|torsade|bradycardia|ventricular tachy",
     "arrhythmia OR \"QT prolongation\" OR torsades", True),
    ("seizure", "癲癇發作／意識障礙", r"seizure|syncope|encephalopath|\bcoma\b|altered mental",
     "seizure OR syncope OR encephalopathy OR coma", True),
    ("injury", "跌倒／外傷", r"\bfalls?\b|trauma|injur|\bburns?\b|motor vehicle|hip fracture",
     "falls OR trauma OR injury OR burn", True),
    ("eye", "眼科", r"ocular|retin|glaucoma|macular|optic neuropathy|uveitis|cataract|ophthalm|dry eye", "retinal OR glaucoma OR macular OR \"optic neuropathy\" OR uveitis OR cataract"),
    ("msk", "骨骼肌肉", r"fracture|osteopor|osteoarthritis|tendon|sarcopenia|bone", "fracture OR osteoporosis OR osteoarthritis"),
    ("infection", "感染", r"infection|sepsis|pneumonia|tuberculosis|zoster|bacter", "infection OR sepsis OR pneumonia"),
    ("gi", "肝膽腸胃", r"liver|hepat|cirrhosis|pancreat|inflammatory bowel|gastro|masld|nafld|biliary", "liver OR cirrhosis OR pancreatitis OR \"inflammatory bowel\""),
    ("repro", "妊娠／生殖", r"pregnan|gestational|fertility|preeclampsia|birth|maternal", "pregnancy OR gestational OR fertility"),
    ("skin", "皮膚", r"psoriasis|dermatitis|hidradenitis|alopecia|skin|acne|vitiligo", "psoriasis OR dermatitis OR hidradenitis OR alopecia"),
    ("autoimmune", "自體免疫", r"lupus|rheumatoid|autoimmun|sjogren|scleroderma|vasculitis", "lupus OR \"rheumatoid arthritis\" OR autoimmune"),
    ("resp", "呼吸道", r"asthma|copd|pulmonary|respiratory|sleep apnea", "asthma OR COPD OR pulmonary"),
    ("thrombo", "血栓／出血", r"thromboembol|thrombosis|bleeding|hemorrhage", "thromboembolism OR thrombosis OR bleeding"),
    ("surgical", "術後併發症", r"postoperative|complication|revision|perioperative|arthroplasty", "postoperative OR \"surgical complications\""),
    ("mortality", "死亡／存活", r"mortality|survival|death", "mortality OR survival"),
]

# 方法關鍵字：比對標題＋摘要
METHODS = [
    ("tte", "Target trial emulation", r"target trial|emulat"),
    ("ac", "Active comparator", r"active[- ]comparator"),
    ("newuser", "New-user design", r"new[- ]user|newly initiat|initiators"),
    ("nco", "陰性對照結果", r"negative control"),
    ("pco", "陽性對照結果", r"positive control"),
    ("lag", "Lag period／landmark", r"landmark|lag[- ]period|lag time|latency"),
    ("compete", "競爭風險", r"competing risk|fine[- ]gray|subdistribution"),
    ("iptw", "IPTW／加權", r"inverse probability|iptw|overlap weight"),
    ("evalue", "E-value", r"e-value"),
    ("mediation", "中介分析", r"mediation"),
    ("external", "外部驗證", r"external validation|validation cohort|replicat"),
    ("ard", "絕對風險差／NNT", r"absolute risk|number needed to treat|risk difference"),
]

# 個別藥物熱度
DRUGS = [
    "semaglutide", "tirzepatide", "liraglutide", "dulaglutide", "retatrutide",
    "empagliflozin", "dapagliflozin", "finerenone", "metformin", "dupilumab",
    "upadacitinib", "lecanemab", "donanemab", "resmetirom", "esketamine",
    "ketamine", "lithium", "naltrexone", "buprenorphine", "psilocybin",
    "apixaban", "pembrolizumab", "inclisiran", "bempedoic", "zuranolone",
]


def compile_list(items):
    return [(i[0], re.compile(i[2], re.I)) for i in items]


def is_em(item) -> bool:
    """字典第 5 欄為 True 者屬於毒物／急診分類。"""
    return len(item) > 4 and bool(item[4])


EXP_RE, OUT_RE, MET_RE = compile_list(EXPOSURES), compile_list(OUTCOMES), compile_list(METHODS)
DRUG_RE = [(d, re.compile(r"\b" + d, re.I)) for d in DRUGS]


# ---------------------------------------------------------------- PubMed
def get(endpoint: str, **params) -> bytes:
    url = EUTILS + endpoint + "?" + urllib.parse.urlencode({**TOOL, **params})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=90) as r:
                return r.read()
        except Exception as exc:  # 網路或 429，退避重試
            wait = 3 * (attempt + 1)
            print(f"  重試（{exc}），{wait}s", file=sys.stderr)
            time.sleep(wait)
    raise SystemExit("PubMed 連線失敗，保留舊資料不更新")


def fetch_all() -> list[dict]:
    s = json.loads(get("esearch.fcgi", db="pubmed", term="TriNetX[Title/Abstract]",
                       reldate=WINDOW_DAYS, datetype="edat", usehistory="y",
                       retmax=0, retmode="json"))["esearchresult"]
    total = int(s["count"])
    print(f"PubMed 近 {WINDOW_DAYS} 天 TriNetX 論文：{total} 篇")
    papers = []
    for start in range(0, total, 200):
        xml = get("efetch.fcgi", db="pubmed", query_key=s["querykey"], WebEnv=s["webenv"],
                  retstart=start, retmax=200, retmode="xml")
        for art in ET.fromstring(xml).iter("PubmedArticle"):
            p = parse(art)
            if p:
                papers.append(p)
        print(f"  已讀 {min(start + 200, total)}/{total}")
        time.sleep(0.4)
    return papers


def europepmc_extra(have: set[str]) -> list[str]:
    """PubMed 只能查標題摘要；用 Europe PMC 的全文分段搜尋，補上只在 Methods 提到 TriNetX 的論文。
    失敗時不影響主流程。"""
    end = dt.date.today()
    start = end - dt.timedelta(days=WINDOW_DAYS)
    query = f"METHODS:TriNetX AND SRC:MED AND FIRST_PDATE:[{start} TO {end}]"
    extra, cursor = [], "*"
    try:
        for _ in range(40):
            url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode(
                {"query": query, "resultType": "idlist", "format": "json",
                 "pageSize": 500, "cursorMark": cursor})
            for attempt in range(4):
                try:
                    with urllib.request.urlopen(url, timeout=120) as r:
                        d = json.loads(r.read())
                    break
                except Exception:
                    if attempt == 3:
                        raise
                    time.sleep(5 * (attempt + 1))
            for hit in d.get("resultList", {}).get("result", []):
                pmid = hit.get("pmid")
                if pmid and pmid not in have:
                    extra.append(pmid)
            nxt = d.get("nextCursorMark")
            if not nxt or nxt == cursor:
                break
            cursor = nxt
            time.sleep(0.3)
    except Exception as exc:
        print(f"  Europe PMC 補充搜尋失敗（{exc}），本次只用 PubMed", file=sys.stderr)
        return []
    return sorted(set(extra))


def fetch_by_ids(pmids: list[str]) -> list[dict]:
    out = []
    for i in range(0, len(pmids), 200):
        data = urllib.parse.urlencode({**TOOL, "db": "pubmed", "id": ",".join(pmids[i:i + 200]),
                                       "retmode": "xml"}).encode()
        for attempt in range(4):
            try:
                with urllib.request.urlopen(EUTILS + "efetch.fcgi", data=data, timeout=90) as r:
                    xml = r.read()
                break
            except Exception:
                time.sleep(3 * (attempt + 1))
        else:
            continue
        out += [p for p in map(parse, ET.fromstring(xml).iter("PubmedArticle")) if p]
        time.sleep(0.4)
    return out


def text(el) -> str:
    return " ".join("".join(el.itertext()).split()) if el is not None else ""


def parse(art) -> dict | None:
    pmid = text(art.find(".//MedlineCitation/PMID"))
    title = text(art.find(".//ArticleTitle"))
    ta = text(art.find(".//MedlineJournalInfo/MedlineTA"))
    if not (pmid and title and ta):
        return None
    abstract = " ".join(text(a) for a in art.iter("AbstractText"))
    date = ""
    for d in art.iter("PubMedPubDate"):
        if d.get("PubStatus") == "pubmed":
            date = "%s-%02d-%02d" % (text(d.find("Year")), int(text(d.find("Month")) or 1),
                                     int(text(d.find("Day")) or 1))
    types = {text(t) for t in art.iter("PublicationType")}
    if types & {"Published Erratum", "Comment", "Letter", "Editorial", "Retraction of Publication"}:
        return None
    both = title + " " + abstract
    return {
        "p": pmid, "t": title.rstrip("."), "j": ta, "d": date, "tier": journal_tier(ta),
        "e": [i for i, r in EXP_RE if r.search(title)],
        "o": [i for i, r in OUT_RE if r.search(title)],
        "m": [i for i, r in MET_RE if r.search(both)],
        "g": [d for d, r in DRUG_RE if r.search(title)],
    }


# ---------------------------------------------------------------- 分析
def analyse(papers: list[dict]) -> dict:
    today = dt.date.today()
    cutoff = (today - dt.timedelta(days=RECENT_DAYS)).isoformat()
    core = [p for p in papers if p["tier"] > 0]

    pair_core = Counter()
    e_tot, o_tot = Counter(), Counter()
    for p in core:
        for e in p["e"]:
            e_tot[e] += 1
            for o in p["o"]:
                pair_core[e, o] += 1
        for o in p["o"]:
            o_tot[o] += 1
    n_core = max(len(core), 1)

    # 題目空格：核心期刊裡該暴露與該結果各自都熱門，但兩者的組合很少
    gaps = []
    for e in (x[0] for x in EXPOSURES):
        for o in (x[0] for x in OUTCOMES):
            expected = e_tot[e] * o_tot[o] / n_core
            if e_tot[e] >= 8 and o_tot[o] >= 8 and expected >= 2.5 and pair_core[e, o] <= 1:
                gaps.append({"e": e, "o": o, "expected": round(expected, 1),
                             "core": pair_core[e, o]})
    gaps.sort(key=lambda g: -g["expected"])

    def momentum(key, universe):
        rec, old = Counter(), Counter()
        for p in core:
            (rec if p["d"] >= cutoff else old).update(p[key])
        rows = []
        for k in universe:
            r, o = rec[k], old[k]
            # 每 90 天的篇數：近期 vs 之前
            rate_old = o * RECENT_DAYS / (WINDOW_DAYS - RECENT_DAYS)
            rows.append({"id": k, "recent": r, "prior_rate": round(rate_old, 1),
                         "ratio": round(r / rate_old, 2) if rate_old >= 1 else None})
        return rows

    rec_core = [p for p in core if p["d"] >= cutoff]
    methods = []
    for m, label, _ in METHODS:
        a = sum(m in p["m"] for p in core)
        t1 = [p for p in core if p["tier"] == 1]
        b = sum(m in p["m"] for p in t1)
        methods.append({"id": m, "label": label,
                        "core_pct": round(100 * a / n_core, 1),
                        "tier1_pct": round(100 * b / max(len(t1), 1), 1)})

    return {
        "generated": today.isoformat(),
        "window_days": WINDOW_DAYS, "recent_days": RECENT_DAYS,
        "counts": {"core": len(core), "tier1": sum(p["tier"] == 1 for p in core),
                   "recent_core": len(rec_core)},
        "exposures": [{"id": x[0], "label": x[1], "q": x[3], "n": e_tot[x[0]], "em": is_em(x)} for x in EXPOSURES],
        "outcomes": [{"id": x[0], "label": x[1], "q": x[3], "n": o_tot[x[0]], "em": is_em(x)} for x in OUTCOMES],
        "matrix": {f"{e}|{o}": n for (e, o), n in pair_core.items()},
        "gaps": gaps[:24],
        "exposure_momentum": momentum("e", [e[0] for e in EXPOSURES]),
        "drug_momentum": [r for r in momentum("g", DRUGS) if r["recent"] + r["prior_rate"] > 0],
        "methods": methods,
        "papers": sorted(({k: p[k] for k in ("p", "t", "j", "d", "tier", "e", "o", "m")}
                          for p in core), key=lambda p: p["d"], reverse=True),
    }


def mark_new(data: dict) -> None:
    """和上一次的 radar.json 比對，標出這次才出現的論文（n=1）。
    同一天重跑時沿用上一次的標記，避免「新增」被洗掉。"""
    try:
        prev = json.loads(OUT.read_text(encoding="utf-8"))
    except Exception:
        return
    if prev.get("generated") == data["generated"]:
        since = prev.get("new_since")
        new = {p["p"] for p in prev.get("papers", []) if p.get("n")}
        new |= {p["p"] for p in data["papers"]} - {p["p"] for p in prev.get("papers", [])}
    else:
        since = prev.get("generated")
        new = {p["p"] for p in data["papers"]} - {p["p"] for p in prev.get("papers", [])}
    if not since:
        return
    for p in data["papers"]:
        if p["p"] in new:
            p["n"] = 1
    data["new_since"] = since
    data["counts"]["new"] = sum(1 for p in data["papers"] if p.get("n"))
    print(f"自 {since} 以來新增 {data['counts']['new']} 篇")


def main() -> None:
    papers = fetch_all()
    extra_ids = europepmc_extra({p["p"] for p in papers})
    if extra_ids:
        extra = fetch_by_ids(extra_ids)
        print(f"Europe PMC 補上只在方法段提到 TriNetX 的論文：{len(extra)} 篇")
        papers += extra
    if len(papers) < 200:
        raise SystemExit(f"只取得 {len(papers)} 篇，疑似抓取不完整，保留舊資料不更新")
    data = analyse(papers)
    mark_new(data)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    c = data["counts"]
    print(f"完成：核心期刊 {c['core']} 篇（旗艦 {c['tier1']}）、"
          f"題目空格 {len(data['gaps'])} 個 → {OUT}")


if __name__ == "__main__":
    main()
