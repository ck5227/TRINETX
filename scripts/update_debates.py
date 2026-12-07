#!/usr/bin/env python3
"""
爭議題目 — 資料更新程式

對下面每個「臨床上常有爭議」的題目，到 PubMed 數五個數字：
  原著（近 10 年）、原著（近 2 年）、隨機試驗、系統性回顧（近 5 年／近 2 年）、TriNetX 論文
再用簡單規則判斷：適合寫系統性回顧、scoping review，還是做 TriNetX 研究。
結果寫成 data/debates.json 給 14-debates.html 讀取。只用 Python 標準函式庫。

要增刪題目：直接改下面的 TOPICS，推上 GitHub 後會自動重跑。
  tx = "yes"     TriNetX 可直接做（暴露與結果都有標準編碼）
       "limited" 可做但有明顯限制（見 txnote）
       "no"      TriNetX 不適合（缺劑量、濃度、時間點等關鍵資訊）
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "debates.json"
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"

AREAS = [
    ("crit", "急重症"),
    ("tox", "毒藥物"),
    ("glp1", "GLP-1"),
    ("lithium", "Lithium"),
    ("dementia", "失智症"),
]

T = lambda area, title, issue, q, tx, txnote="": dict(  # noqa: E731
    area=area, title=title, issue=issue, q=q, tx=tx, txnote=txnote)

TOPICS = [
    # ------------------------------------------------------------ 急重症
    T("crit", "敗血症輸液：平衡晶體液 vs 生理食鹽水",
      "幾個大型試驗結論不一致，效益可能取決於輸液量、病人族群與給藥時機。",
      '(sepsis OR "septic shock" OR "critically ill") AND ("balanced crystalloid" OR "balanced solution" OR "lactated Ringer" OR Plasma-Lyte) AND saline',
      "limited", "輸液種類與輸注量在 EHR 編碼中不完整"),
    T("crit", "敗血性休克：類固醇與是否合併 fludrocortisone",
      "對死亡率的效益在各試驗間不一致；單用 hydrocortisone 或併用 fludrocortisone 何者較好仍在爭論。",
      '"septic shock" AND (hydrocortisone OR corticosteroid) AND (fludrocortisone OR mortality)',
      "limited", "可比較有無用藥，但休克嚴重度難以控制"),
    T("crit", "升壓劑：早期給予與周邊靜脈給藥",
      "多早開始、能否安全地從周邊靜脈給、何時加第二線藥物，各指引與研究說法不同。",
      '(norepinephrine OR vasopressor) AND (sepsis OR "septic shock") AND (early OR timing OR peripheral)',
      "no", "缺給藥時間點與給藥途徑"),
    T("crit", "急診插管誘導：ketamine vs etomidate",
      "etomidate 的腎上腺抑制是否影響預後、ketamine 是否造成較多低血壓，試驗結果不一致。",
      '(ketamine AND etomidate) AND (intubation OR "rapid sequence")',
      "limited", "誘導藥有紀錄，但插管當下的血行動力學缺乏"),
    T("crit", "心跳停止後：目標體溫管理",
      "低溫是否優於單純避免發燒，大型試驗與先前研究結論相反，目標溫度與適用族群仍有爭議。",
      '("cardiac arrest") AND ("targeted temperature management" OR hypothermia) AND (normothermia OR outcome OR mortality)',
      "limited", "有處置碼，但目標溫度與達標時間缺乏"),
    T("crit", "到院前心跳停止：ECPR",
      "幾個隨機試驗結果互相矛盾，效益高度取決於系統成熟度與選案標準。",
      '("extracorporeal cardiopulmonary resuscitation" OR ECPR) AND ("out-of-hospital cardiac arrest" OR OHCA)',
      "limited", "有 ECMO 處置碼，但無 low-flow 時間與選案資訊"),
    T("crit", "心跳停止用藥：epinephrine、鈣、抗心律不整藥",
      "腎上腺素提高恢復循環率但神經學預後效益不明；鈣與抗心律不整藥的角色也有爭議。",
      '"cardiac arrest" AND (epinephrine OR adrenaline OR calcium OR amiodarone OR lidocaine) AND (neurological OR survival)',
      "no", "缺急救過程的給藥時序"),
    T("crit", "Tranexamic acid：腸胃道出血、創傷、腦出血",
      "在創傷與產後出血有效，但腸胃道出血的大型試驗未見效益且血栓增加；各適應症不能互相外推。",
      '"tranexamic acid" AND ("gastrointestinal bleeding" OR "intracerebral hemorrhage" OR trauma) AND (mortality OR thromboembolic)',
      "yes", "藥物與出血、血栓結果都有編碼"),
    T("crit", "重症氧氣目標：保守 vs 寬鬆",
      "多個試驗結論不一，可能因族群（缺氧性腦傷、ARDS）而異。",
      '("conservative oxygen" OR "oxygen target" OR "oxygenation target") AND ("intensive care" OR "critically ill" OR "mechanical ventilation")',
      "no", "缺連續的血氧與 FiO2 資料"),
    T("crit", "嚴重代謝性酸中毒：是否給 bicarbonate",
      "整體無明顯效益，但合併急性腎損傷的次族群可能受益；適應症與閾值各家不同。",
      '("sodium bicarbonate") AND ("metabolic acidosis" OR "lactic acidosis") AND ("critically ill" OR "intensive care" OR mortality)',
      "limited", "藥物有紀錄，酸中毒嚴重度需靠檢驗值且缺值多"),
    T("crit", "ICU 譫妄：haloperidol 與 dexmedetomidine",
      "抗精神病藥是否縮短譫妄或改善存活，試驗結果不一致；dexmedetomidine 的預防效果也有爭議。",
      '(delirium) AND ("intensive care" OR "critically ill") AND (haloperidol OR antipsychotic OR dexmedetomidine) AND (trial OR mortality)',
      "limited", "譫妄編碼嚴重低估"),
    T("crit", "中危險肺栓塞：溶栓與導管治療",
      "全身性溶栓降低惡化但增加出血；導管治療證據仍以替代終點為主。",
      '("pulmonary embolism") AND ("intermediate-risk" OR submassive) AND (thrombolysis OR "catheter-directed")',
      "yes", "處置與結果均可編碼，嚴重度分級需代理變項"),

    # ------------------------------------------------------------ 毒藥物
    T("tox", "Acetaminophen 中毒：縮短／簡化 NAC 療程與 fomepizole 輔助",
      "兩袋或短療程是否與傳統三袋等效、何時可提早停藥、大量中毒是否加 fomepizole，各中心作法不同。",
      '(acetaminophen OR paracetamol) AND (overdose OR poisoning) AND acetylcysteine AND (regimen OR "two-bag" OR shortened OR abbreviated OR fomepizole)',
      "limited", "有藥物與肝損傷結果，但無服用量、時間與血中濃度"),
    T("tox", "活性碳：單劑、多劑與給予時機",
      "超過一小時後是否仍有益、哪些中毒值得多劑活性碳，證據多來自志願者研究與觀察性資料。",
      '("activated charcoal") AND (poisoning OR overdose) AND (outcome OR efficacy OR "multiple-dose" OR timing)',
      "no", "缺服毒時間與劑量"),
    T("tox", "有機磷中毒：oxime（pralidoxime）的效益",
      "隨機試驗與統合分析多未顯示降低死亡率，但劑量、給藥時機與農藥種類的異質性大。",
      '(organophosphate OR organophosphorus) AND poisoning AND (pralidoxime OR oxime) AND (mortality OR trial)',
      "no", "病例集中在亞洲，美國為主的網絡個案極少"),
    T("tox", "一氧化碳中毒：高壓氧的效益與適應症",
      "對預防遲發性神經後遺症的效益，隨機試驗結論不一；適應症、療程次數與時間窗沒有共識。",
      '("carbon monoxide") AND poisoning AND ("hyperbaric oxygen") AND (neurological OR sequelae OR outcome)',
      "limited", "診斷與高壓氧處置有編碼，但缺 COHb 與暴露時間"),
    T("tox", "Lipid emulsion 用於非局部麻醉藥中毒",
      "證據以病例報告與動物研究為主，可能干擾檢驗與體外循環；適應症存在分歧。",
      '("lipid emulsion" OR "intralipid") AND (poisoning OR overdose OR toxicity) NOT "local anesthetic"',
      "no", "個案少且無法辨識用途"),
    T("tox", "鈣離子阻斷劑／乙型阻斷劑中毒：高劑量胰島素、升壓劑與 ECMO",
      "治療順序與何時轉體外循環主要靠觀察性資料與專家共識。",
      '("calcium channel blocker" OR "beta-blocker" OR "beta blocker") AND (overdose OR poisoning) AND ("high-dose insulin" OR "hyperinsulinemia" OR ECMO OR "extracorporeal")',
      "limited", "可辨識中毒與 ECMO，但治療劑量缺乏"),
    T("tox", "體外循環（ECMO）用於中毒性休克",
      "存活率看似優於其他原因的心因性休克，但全是觀察性資料，選案偏差大。",
      '(ECMO OR "extracorporeal membrane oxygenation" OR "extracorporeal life support") AND (poisoning OR intoxication OR overdose)',
      "yes", "中毒診斷碼與 ECMO 處置碼皆存在"),
    T("tox", "有毒醇類：fomepizole、酒精與透析時機",
      "有 fomepizole 後是否還需要透析、以什麼指標決定，各指引不同。",
      '(methanol OR "ethylene glycol") AND poisoning AND (fomepizole OR ethanol OR hemodialysis)',
      "limited", "個案少，缺血中濃度與滲透壓差"),
    T("tox", "巴拉刈中毒：免疫抑制治療",
      "cyclophosphamide 合併類固醇的效益，各研究結論不一致。",
      'paraquat AND poisoning AND (immunosuppress* OR cyclophosphamide OR methylprednisolone OR glucocorticoid)',
      "no", "美國為主的網絡幾乎沒有個案"),
    T("tox", "蛇咬傷：抗蛇毒血清劑量與預防性抗生素",
      "劑量多依經驗；是否常規給預防性抗生素、何時手術介入，區域差異大。",
      '(snakebite OR "snake bite" OR envenomation) AND (antivenom OR antibiotic*) AND (dose OR dosing OR prophylactic OR outcome)',
      "limited", "蛇種與台灣不同，外推性有限"),
    T("tox", "固殺草（glufosinate）中毒：遲發神經毒性的預測",
      "哪些指標能早期預測遲發性意識障礙與呼吸衰竭，目前以小型回溯研究為主。",
      'glufosinate AND (poisoning OR intoxication)',
      "no", "東亞特有，網絡內無個案"),
    T("tox", "Fentanyl 時代的 naloxone 劑量與 buprenorphine 起始",
      "是否需要更高劑量 naloxone、如何避免誘發性戒斷，資料多為觀察性且彼此矛盾。",
      '(naloxone AND (dose OR dosing) AND fentanyl) OR (buprenorphine AND ("precipitated withdrawal" OR "high-dose initiation" OR "low-dose initiation"))',
      "yes", "藥物、過量與急診回診都有編碼"),
    T("tox", "酒精戒斷：phenobarbital vs benzodiazepines",
      "phenobarbital 是否減少插管與 ICU 入住，研究結果不一致且多為回溯性。",
      '"alcohol withdrawal" AND phenobarbital AND (benzodiazepine* OR lorazepam OR diazepam)',
      "yes", "診斷、藥物與插管／ICU 結果均可編碼"),
    T("tox", "Metformin 相關乳酸中毒：透析適應症",
      "以乳酸、pH 還是腎功能決定透析，建議主要來自病例系列。",
      'metformin AND ("lactic acidosis") AND (hemodialysis OR dialysis OR extracorporeal)',
      "limited", "可辨識診斷與透析，但因果與嚴重度難判"),
    T("tox", "大麻劇吐症候群：haloperidol、capsaicin 與傳統止吐藥",
      "小型試驗顯示 haloperidol 與 capsaicin 可能較有效，但樣本小、結果不一。",
      '("cannabinoid hyperemesis" OR "cannabis hyperemesis") AND (haloperidol OR droperidol OR capsaicin OR treatment)',
      "yes", "診斷碼與藥物都有，可看急診回診"),
    T("tox", "Benzodiazepine 過量：flumazenil 的風險與效益",
      "誘發癲癇的風險是否被高估、哪些病人可安全使用，看法分歧。",
      'flumazenil AND (overdose OR poisoning) AND (seizure OR safety OR adverse)',
      "limited", "藥物有紀錄，但混合中毒與適應症不明"),
    T("tox", "Digoxin 中毒：Fab 的劑量與適應症",
      "低劑量滴定是否足夠、慢性中毒是否受益，以觀察性資料為主。",
      'digoxin AND (toxicity OR poisoning) AND (Fab OR "digoxin immune" OR antibod*)',
      "limited", "個案數有限，缺血中濃度"),

    T("tox", "水楊酸中毒：透析門檻與插管風險",
      "以血中濃度、酸鹼狀態還是臨床表現決定透析；插管是否加速惡化、如何避免，建議多來自病例系列。",
      '(salicylate OR aspirin) AND (poisoning OR overdose OR toxicity) AND (hemodialysis OR dialysis OR intubation OR "mechanical ventilation")',
      "limited", "個案有限，缺血中濃度與酸鹼資料"),
    T("tox", "三環抗憂鬱劑中毒：sodium bicarbonate 與後線治療",
      "碳酸氫鈉的目標與終點、何時改用高張食鹽水、lipid emulsion 或體外循環，以動物研究與病例報告為主。",
      '("tricyclic antidepressant*" OR amitriptyline) AND (overdose OR poisoning) AND ("sodium bicarbonate" OR "hypertonic" OR "lipid emulsion" OR treatment)',
      "limited", "可辨識中毒診斷，但心電圖與治療細節缺乏"),
    T("tox", "Valproic acid 中毒：L-carnitine 與透析",
      "L-carnitine 是否改善高血氨與預後、何時需要透析，證據以病例系列為主。",
      '("valproic acid" OR valproate) AND (overdose OR poisoning OR toxicity OR hyperammonemi*) AND (carnitine OR hemodialysis OR dialysis)',
      "limited", "藥物與高血氨有編碼，但濃度缺值多"),
    T("tox", "Bupropion 中毒：遲發癲癇、心毒性與 ECMO",
      "觀察多久才安全、緩釋劑型如何處置、嚴重心毒性是否及早上體外循環，沒有共識。",
      'bupropion AND (overdose OR poisoning OR toxicity) AND (seizure* OR cardiotoxicity OR ECMO OR "extracorporeal" OR outcome)',
      "yes", "中毒診斷、癲癇與 ECMO 均可編碼"),

    # ------------------------------------------------------------ GLP-1
    T("glp1", "GLP-1RA：術前停藥與麻醉吸入風險",
      "胃排空延遲是否真的增加吸入性肺炎，各學會的停藥建議前後不一，觀察性研究結論分歧。",
      '("GLP-1" OR "glucagon-like peptide-1" OR semaglutide) AND (aspiration OR "gastric emptying" OR "residual gastric") AND (anesthesia OR endoscopy OR perioperative OR surgery)',
      "yes", "藥物、手術與吸入性肺炎均可編碼"),
    T("glp1", "GLP-1RA：胰臟炎與胰臟癌",
      "藥物不良事件通報顯示訊號，但試驗與世代研究多未證實。",
      '("GLP-1" OR "glucagon-like peptide-1" OR semaglutide OR liraglutide OR tirzepatide) AND (pancreatitis OR "pancreatic cancer")',
      "yes"),
    T("glp1", "GLP-1RA：甲狀腺癌",
      "動物實驗有訊號；人類研究有的顯示風險上升、有的沒有，偵測偏差是主要爭點。",
      '("GLP-1" OR "glucagon-like peptide-1" OR semaglutide OR liraglutide) AND "thyroid cancer"',
      "yes", "需處理偵測偏差與短追蹤"),
    T("glp1", "GLP-1RA：自殺意念與精神科安全性",
      "通報資料曾引發監管單位調查，但多數世代研究顯示無增加甚至較低，對照組選擇影響很大。",
      '("GLP-1" OR "glucagon-like peptide-1" OR semaglutide OR tirzepatide) AND (suicid* OR depression OR psychiatric)',
      "yes"),
    T("glp1", "GLP-1RA：肌肉流失、肌少症與骨折",
      "減去的體重中瘦體組織佔比是否有臨床意義、是否增加骨折，結論不一。",
      '("GLP-1" OR "glucagon-like peptide-1" OR semaglutide OR tirzepatide) AND (sarcopenia OR "lean mass" OR "muscle mass" OR fracture)',
      "limited", "骨折可編碼；肌肉量無資料"),
    T("glp1", "GLP-1RA：酒精與物質使用疾患",
      "觀察性研究一致顯示風險較低，但隨機試驗小且結果混雜。",
      '("GLP-1" OR "glucagon-like peptide-1" OR semaglutide OR tirzepatide) AND ("alcohol use disorder" OR "substance use" OR "opioid use disorder" OR addiction)',
      "yes"),
    T("glp1", "GLP-1RA：失智與神經保護",
      "世代研究顯示保護效果，但阿茲海默症的隨機試驗未達主要終點；觀察性與試驗證據的落差是討論焦點。",
      '("GLP-1" OR "glucagon-like peptide-1" OR semaglutide OR liraglutide) AND (dementia OR Alzheimer* OR "cognitive decline")',
      "yes", "已有多篇；新意在於解釋與試驗的落差"),
    T("glp1", "GLP-1RA：腸阻塞、胃輕癱等腸胃道嚴重事件",
      "相對風險上升但絕對風險低，各研究的對照組不同導致估計差異大。",
      '("GLP-1" OR "glucagon-like peptide-1" OR semaglutide OR liraglutide) AND (gastroparesis OR "bowel obstruction" OR ileus OR "intestinal obstruction")',
      "yes"),
    T("glp1", "GLP-1RA：受孕前後暴露的安全性",
      "人類資料有限，停藥時機的建議主要來自動物研究與藥物動力學推估。",
      '("GLP-1" OR "glucagon-like peptide-1" OR semaglutide OR tirzepatide) AND (pregnancy OR periconception* OR preconception OR "congenital malformation")',
      "yes", "母嬰資料連結有限"),
    T("glp1", "GLP-1RA：停藥後復胖與長期用藥必要性",
      "停藥後體重與代謝指標回升的幅度與速度，以及間歇用藥是否可行。",
      '(semaglutide OR tirzepatide OR liraglutide) AND (discontinuation OR withdrawal OR cessation) AND ("weight regain" OR "weight rebound" OR regain)',
      "limited", "停藥時點只能用處方中斷推估"),

    # ------------------------------------------------------------ Lithium
    T("lithium", "Lithium：長期使用與慢性腎臟病",
      "風險是否被早期高濃度治療的資料誇大、現代低濃度下風險多大，各世代研究估計差異大。",
      'lithium AND ("chronic kidney disease" OR "renal function" OR "kidney function" OR nephrotoxicity) AND (long-term OR cohort)',
      "yes"),
    T("lithium", "Lithium：是否降低失智風險",
      "觀察性研究多顯示保護，但受適應症與存活偏差影響；低劑量鋰的試驗規模小。",
      'lithium AND (dementia OR Alzheimer* OR "cognitive decline" OR "mild cognitive impairment")',
      "yes"),
    T("lithium", "Lithium：預防自殺的效果",
      "早期統合分析支持，但近年的隨機試驗未顯示效益，兩者如何解讀仍有爭論。",
      'lithium AND (suicide OR suicidal OR "self-harm") AND (trial OR cohort OR meta-analysis)',
      "yes"),
    T("lithium", "Lithium 中毒：血液透析的門檻",
      "以血中濃度、腎功能還是神經症狀決定透析，建議主要來自觀察性資料與專家共識。",
      'lithium AND (toxicity OR poisoning OR intoxication) AND (hemodialysis OR dialysis OR extracorporeal)',
      "limited", "可辨識中毒與透析，但血鋰濃度缺值多"),
    T("lithium", "Lithium：懷孕期使用與先天性心臟異常",
      "風險確實存在但比早期估計小很多，是否停藥需與復發風險權衡。",
      'lithium AND pregnancy AND (malformation* OR Ebstein OR "cardiac malformation" OR teratogen*)',
      "limited", "母嬰連結有限"),
    T("lithium", "Lithium：與 NSAID、ACEI／ARB、利尿劑併用的中毒風險",
      "交互作用的臨床重要性、哪一類風險最高、是否需要避免併用，資料有限且不一致。",
      'lithium AND (NSAID* OR "non-steroidal" OR diuretic* OR "ACE inhibitor*" OR "angiotensin") AND (toxicity OR interaction)',
      "yes", "併用藥物與中毒診斷都有編碼"),
    T("lithium", "Lithium：老年人的目標血中濃度",
      "較低濃度是否仍有效、如何兼顧腎臟與神經毒性，證據以小型研究為主。",
      'lithium AND (elderly OR "older adults" OR geriatric OR "late-life") AND ("serum level*" OR "serum concentration" OR dose OR dosing)',
      "limited", "血鋰濃度缺值多"),
    T("lithium", "Lithium：甲狀腺與副甲狀腺功能異常",
      "發生率估計差異大，監測頻率與是否需要停藥沒有共識。",
      'lithium AND (hypothyroidism OR hyperparathyroidism OR hypercalcemia OR thyroid)',
      "yes"),

    # ------------------------------------------------------------ 失智症
    T("dementia", "抗類澱粉單株抗體：臨床意義與 ARIA 風險",
      "統計上延緩退化，但效果是否達臨床有感、風險與費用是否值得，各國評估結論不同。",
      '(lecanemab OR donanemab OR aducanumab OR "anti-amyloid") AND (Alzheimer*) AND (ARIA OR "clinical meaningfulness" OR efficacy OR safety)',
      "limited", "新藥使用人數仍少，追蹤短"),
    T("dementia", "帶狀疱疹疫苗與失智風險",
      "自然實驗研究顯示保護效果，但機轉不明，是否為健康接種者偏差仍有討論。",
      '("herpes zoster" OR shingles OR zoster) AND vaccin* AND (dementia OR Alzheimer*)',
      "yes", "需嚴格處理健康接種者偏差"),
    T("dementia", "抗膽鹼藥、benzodiazepine、PPI 與失智",
      "關聯是否為因果，還是前驅症狀導致用藥（反向因果），研究結論長期分歧。",
      '(anticholinergic* OR benzodiazepine* OR "proton pump inhibitor*") AND (dementia OR Alzheimer*) AND (risk OR cohort)',
      "yes", "必須做 lag period 處理反向因果"),
    T("dementia", "聽力損失介入（助聽器）與認知退化",
      "觀察性研究支持，但隨機試驗只在高風險次族群看到效益。",
      '("hearing aid*" OR "hearing intervention" OR "cochlear implant*") AND (dementia OR "cognitive decline")',
      "limited", "助聽器使用多數未被編碼"),
    T("dementia", "失智症行為精神症狀：抗精神病藥的死亡風險與替代藥物",
      "風險大小是否因藥物、劑量、療程而異，新核准藥物的效益幅度是否有臨床意義。",
      '(antipsychotic* OR brexpiprazole OR risperidone OR quetiapine) AND dementia AND (mortality OR agitation) AND (risk OR trial)',
      "yes"),
    T("dementia", "SGLT2 抑制劑、metformin 與失智",
      "各降血糖藥互相比較時，結論隨對照組改變而翻轉。",
      '("SGLT2" OR "sodium-glucose" OR metformin) AND (dementia OR Alzheimer*) AND (risk OR cohort OR incidence)',
      "yes", "已有多篇；需多個對照組"),
    T("dementia", "Statin 與認知功能／失智",
      "觀察性研究顯示保護、試驗顯示中性、通報資料顯示可逆的認知副作用，三類證據方向不同。",
      'statin* AND (dementia OR Alzheimer* OR "cognitive impairment") AND (risk OR cohort OR trial)',
      "yes"),
    T("dementia", "停經荷爾蒙治療與失智：時機假說",
      "早期開始是否保護、晚期開始是否有害，不同世代與試驗結論不一。",
      '("hormone therapy" OR "hormone replacement" OR "estrogen therapy") AND (dementia OR Alzheimer*) AND (menopaus* OR timing)',
      "yes"),
    T("dementia", "譫妄之後的失智風險",
      "譫妄是造成失智、加速既有退化，還是只是揭露未診斷的失智，因果方向難以釐清。",
      'delirium AND ("incident dementia" OR "subsequent dementia" OR "risk of dementia" OR "long-term cognitive")',
      "limited", "譫妄編碼低估；基線認知狀態未知"),
    T("dementia", "全身麻醉、手術與日後失智",
      "風險是來自麻醉本身、手術壓力，還是需要手術的疾病，研究結論不一致。",
      '("general anesthesia" OR "general anaesthesia" OR surgery) AND ("risk of dementia" OR "incident dementia" OR "subsequent dementia")',
      "yes", "需主動對照（區域麻醉）設計"),
    T("dementia", "創傷性腦傷（含輕度）與失智",
      "單次輕度腦傷是否增加風險、劑量反應關係為何，受回憶偏差與反向因果影響。",
      '("traumatic brain injury" OR concussion) AND ("risk of dementia" OR "incident dementia" OR Alzheimer*) AND cohort',
      "yes"),
]


# 對應到 https://tox.tw/ 的臨床整理（標題關鍵字 → 專頁路徑，或首頁卡片／段落的 #錨點）。
# 比對時專頁與首頁卡片都要看；沒有對應者，頁面會標示「tox.tw 尚未收錄」。
TOXTW = {
    "Acetaminophen 中毒": "acetaminophen/",
    "有機磷中毒": "organophosphate/",
    "Lipid emulsion": "local-anesthetics/",
    "鈣離子阻斷劑": "ccb-betablocker/",
    "有毒醇類": "methanol/",
    "Benzodiazepine 過量": "antidote/",
    "Digoxin 中毒": "digoxin/",
    "水楊酸中毒": "salicylates/",
    "三環抗憂鬱劑中毒": "tca/",
    "Valproic acid 中毒": "valproic-acid/",
    "Bupropion 中毒": "bupropion/",
    "活性碳": "#decontamination",
    "一氧化碳中毒": "#card-co",
    "體外循環（ECMO）": "#ecmo-role",
    "巴拉刈中毒": "#card-paraquat",
    "蛇咬傷": "#card-snakebite",
    "固殺草": "#card-glufosinate",
    "Fentanyl 時代": "#card-opioid",
    "酒精戒斷": "#card-alcohol-withdrawal",
    "Metformin 相關乳酸中毒": "#card-metformin",
    "大麻劇吐症候群": "#card-chs",
    "Lithium 中毒": "lithium/",
    "Lithium：與 NSAID": "lithium/",
}


def toxtw(title: str) -> str:
    for key, path in TOXTW.items():
        if title.startswith(key):
            return "https://tox.tw/" + path
    return ""


def verify_toxtw() -> set[str]:
    """每次更新時實際連到 tox.tw，確認對照表裡的專頁與首頁錨點都還在。
    回傳失效的網址；失效的連結不會顯示在頁面上（改標示尚未收錄）。連不上 tox.tw 時不做任何判斷。"""
    try:
        with urllib.request.urlopen("https://tox.tw/", timeout=30) as r:
            home = r.read().decode("utf-8", "replace")
        with urllib.request.urlopen("https://tox.tw/sitemap.xml", timeout=30) as r:
            sitemap = r.read().decode("utf-8", "replace")
    except Exception as exc:
        print(f"  無法連到 tox.tw（{exc}），本次略過連結驗證", file=sys.stderr)
        return set()
    bad = set()
    for path in set(TOXTW.values()):
        ok = (f'id="{path[1:]}"' in home) if path.startswith("#") else (f"https://tox.tw/{path}<" in sitemap)
        if not ok:
            bad.add("https://tox.tw/" + path)
            print(f"  tox.tw 連結失效：{path}", file=sys.stderr)
    return bad


def changes(prev: dict, out: list[dict], today: str) -> tuple[str, list[dict]]:
    """和上一次的資料比對，列出值得注意的變動。同一天重跑時沿用上一次的比較基準。"""
    if not prev:
        return "", []
    if prev.get("generated") == today:
        return prev.get("changed_since", ""), prev.get("changed", [])
    old = {t["title"]: t for t in prev.get("topics", [])}
    ch = []
    for t in out:
        o = old.get(t["title"])
        if not o:
            ch.append({"title": t["title"], "area": t["area"], "what": "新增的題目"})
            continue
        notes = []
        d_sr = t["m"]["sr5"] - o["m"]["sr5"]
        d_tx = t["m"]["trinetx"] - o["m"]["trinetx"]
        d_rct = t["m"]["rct"] - o["m"]["rct"]
        if d_sr > 0:
            notes.append(f"多了 {d_sr} 篇系統性回顧")
        if d_tx > 0:
            notes.append(f"多了 {d_tx} 篇 TriNetX 論文")
        if d_rct > 0:
            notes.append(f"多了 {d_rct} 篇隨機試驗")
        was, now = {g["k"] for g in o["tags"]}, {g["k"] for g in t["tags"]}
        if was != now:
            gained = [g["t"] for g in t["tags"] if g["k"] in now - was]
            lost = [g["t"] for g in o["tags"] if g["k"] in was - now]
            if gained:
                notes.append("建議變為：" + "、".join(gained))
            elif lost:
                notes.append("不再是：" + "、".join(lost))
        if notes:
            ch.append({"title": t["title"], "area": t["area"], "what": "；".join(notes)})
    return prev.get("generated", ""), ch


def count(term: str, years: float | None = None) -> int:
    params = {"db": "pubmed", "term": term, "retmax": 0, "retmode": "json",
              "tool": "trinetx-radar", "email": "noreply@example.com"}
    if years:
        params.update(reldate=int(365.25 * years), datetype="pdat")
    url = EUTILS + "?" + urllib.parse.urlencode(params)
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                res = json.loads(r.read())["esearchresult"]
            time.sleep(0.36)
            return int(res["count"])
        except Exception as exc:
            wait = 3 * (attempt + 1)
            print(f"  重試（{exc}），{wait}s", file=sys.stderr)
            time.sleep(wait)
    raise SystemExit("PubMed 連線失敗，保留舊資料不更新")


REVIEW = '(systematic[sb] OR "meta-analysis"[pt] OR "scoping review"[ti])'
NOT_REVIEW = 'NOT (review[pt] OR "meta-analysis"[pt] OR systematic[sb] OR editorial[pt] OR comment[pt] OR letter[pt])'


def advise(m: dict, tx: str) -> tuple[list[dict], str]:
    """回傳 (建議標籤清單, 一句話理由)。規則刻意簡單，方便人工覆核。"""
    tags, why = [], []
    if m["sr2"] >= 6:
        tags.append({"k": "sat", "t": "回顧已多，需要新角度"})
        why.append(f"近兩年已有 {m['sr2']} 篇系統性回顧；除非做 umbrella review 或網絡統合分析")
    elif m["primary10"] < 60:
        tags.append({"k": "scoping", "t": "適合 scoping review／病例系列彙整"})
        why.append(f"十年內原著只有 {m['primary10']} 篇，證據零散，適合先整理全貌而非做統合分析")
    elif m["sr2"] == 0 and m["primary2"] >= 8:
        tags.append({"k": "sr", "t": "適合系統性回顧"})
        why.append(f"近兩年有 {m['primary2']} 篇新原著，但沒有新的系統性回顧")
    elif m["sr2"] <= 2 and m["primary2"] >= 25:
        tags.append({"k": "sr", "t": "可更新系統性回顧"})
        why.append(f"近兩年新原著 {m['primary2']} 篇，系統性回顧只有 {m['sr2']} 篇")
    if m["rct"] >= 8 and any(t["k"] == "sr" for t in tags):
        why.append(f"有 {m['rct']} 篇隨機試驗，可做統合分析")

    if tx == "yes":
        if m["trinetx"] <= 2:
            tags.append({"k": "tx", "t": "TriNetX 可做，幾乎沒人做"})
            why.append(f"暴露與結果都可編碼，TriNetX 論文僅 {m['trinetx']} 篇")
        elif m["trinetx"] <= 8:
            tags.append({"k": "tx2", "t": "TriNetX 可做，需與前作區隔"})
            why.append(f"已有 {m['trinetx']} 篇 TriNetX 論文，要換對照組、族群或結果")
        else:
            tags.append({"k": "sat", "t": "TriNetX 已擁擠"})
            why.append(f"TriNetX 論文已 {m['trinetx']} 篇")
    elif tx == "limited" and m["trinetx"] <= 3:
        tags.append({"k": "tx2", "t": "TriNetX 可嘗試，但有資料限制"})
    if not tags:
        tags.append({"k": "none", "t": "目前沒有明顯缺口"})
        why.append("原著與回顧的數量大致平衡")
    return tags, "；".join(why) + "。"


def main() -> None:
    try:
        prev = json.loads(OUT.read_text(encoding="utf-8"))
    except Exception:
        prev = {}
    dead = verify_toxtw()
    out = []
    for i, t in enumerate(TOPICS, 1):
        q = "(" + t["q"] + ")"
        m = {
            "primary10": count(f"{q} {NOT_REVIEW}", 10),
            "primary2": count(f"{q} {NOT_REVIEW}", 2),
            "rct": count(f'{q} AND "randomized controlled trial"[pt]', 10),
            "sr5": count(f"{q} AND {REVIEW}", 5),
            "sr2": count(f"{q} AND {REVIEW}", 2),
            "trinetx": count(f"{q} AND TriNetX[tiab]"),
        }
        tags, why = advise(m, t["tx"])
        out.append({**t, "m": m, "tags": tags, "why": why, "tw": "" if toxtw(t["title"]) in dead else toxtw(t["title"])})
        print(f"[{i}/{len(TOPICS)}] {t['title'][:28]}  {m}")
    today = dt.date.today().isoformat()
    since, changed = changes(prev, out, today)
    data = {"generated": today,
            "areas": [{"id": a, "label": l} for a, l in AREAS],
            "review_filter": REVIEW, "topics": out,
            "changed_since": since, "changed": changed}
    print(f"自 {since or '（無前次資料）'} 以來有變動的題目：{len(changed)} 個")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"完成：{len(out)} 個題目 → {OUT}")


if __name__ == "__main__":
    main()
