# TriNetX 高分期刊方法學範本

> 單一真實來源。給 AI 助理（Claude Code / Claude Pro / Gemini Antigravity）載入，
> 作為設計與審查 TriNetX 研究時的方法學基準。
> 最後更新：2026-12-24 ・ 文獻範圍：2024-01 至 2026-12（第 8 節 GLP-1 專章另含 2024 年）

---

## 0. 這份文件怎麼用

當使用者要求設計、修改或審查一個 TriNetX 研究時：

1. 先對照第 2 節的「十六項方法學檢查表」，指出缺了哪幾項。
2. 用第 3 節的句型產出方法段落草稿。
3. 第 4 節標示哪些分析**平台介面做不到**，必須下載資料用 R——不要假設使用者有下載權限，先問。
4. 第 5 節是可直接引用的近期高分文獻；需要更新時用第 6 節的 PubMed 查詢重跑。
5. **研究涉及 GLP-1RA／tirzepatide 時，一律先讀第 8 節 GLP-1 專章**（對照組選擇、紅旗、GI 陽性對照、速查清單）。

---

## 1. 高分期刊 TriNetX 研究的共同骨架

2025–2026 年刊在 Ann Oncol / JAMA 系列 / Nat Commun / eClinicalMedicine / Diabetes Care
的 TriNetX 論文，幾乎都是同一個骨架：

```
Target trial emulation 框架
  └─ Active comparator, new-user design
       └─ 1:1 傾向分數配對（greedy NN, caliper 0.1 logit SD, 不放回）
            └─ SMD < 0.1 平衡檢查
                 └─ Kaplan–Meier + Cox HR（ITT）
                      └─ 一整組敏感度分析（lag / 競爭風險 / IPTW / E-value / 負對照）
```

**關鍵認知：主分析本身不是加分項，它是門檻。**
高分與低分 TriNetX 論文的差別幾乎全在最後那一層敏感度分析的完整度。

---

## 2. 十六項方法學檢查表

審查任何 TriNetX 研究設計時逐項核對。標示 ⬛ 的是高分期刊幾乎必備。

### 設計
- ⬛ **1. Target trial emulation 框架**，並附 Protocol Summary 表（eligibility / treatment
  strategies / assignment / follow-up / outcome / causal contrast / analysis plan）
- ⬛ **2. Active comparator**——對照組必須是「接受另一種治療的人」，不是「沒用藥的人」。
  用非使用者當對照會引入 healthy-user bias 與 confounding by indication。
  例：GLP-1RA vs 飲食／運動衛教；Lithium vs Valproate；SGLT2i vs Metformin。
- ⬛ **3. New-user design**——index date ＝ 首次處方日，排除既往使用者。
- **4. 暴露需 ≥2 次處方**（降低暴露錯分類）。TriNetX 介面：number of instances ≥ 2。
  ⚠️ index 定在第 1 次處方時，要求第 2 次會造成 **immortal time bias**。預設放敏感度分析；
  若放主分析，兩組要求必須相同，且結果從 landmark（涵蓋第 2 次處方期限）之後起算。
- ⬛ **5. 兩組 index date 必須是可比較的臨床決策點**，不可一組用「開始用藥」另一組用「首次診斷」。
  **LIVE 平台不能指派 pseudo-index date**（隨機抽日期、或把用藥組日期複製給對照都做不到）；
  2026 年已有論文點名 8 篇這樣寫的 TriNetX 研究，並指出多數 AI 工具會給錯誤建議（PMID 41721987）。
- **6. 收案起點對齊藥物可得時間**（例：GLP-1RA 減重適應症 2014-12-23 FDA 核准）。
- **7. 排除同時具備兩種暴露者。**

### 共變項與配對
- ⬛ **8. Baseline 時間窗明確寫出。** 慣例 index 前 1 年；部分論文用 30 天（會嚴重低估共病，
  若採用務必另跑 1 年當敏感度分析）。**平台限制：所有共變項共用同一個窗口，無法分開設定。**
- ⬛ **9. 共變項涵蓋人口學 + 共病 + 用藥 + 醫療利用行為。**
  特別不可漏：癌症篩檢史（`Z12`）、個人／家族癌症史（`Z85`/`Z80`）、長期用藥（`Z79.8`）、
  菸（`Z72.0`/`F17`）、酒（`F10.9`）、社經風險（`Z55-Z65`）。
  這幾項是在代理「健康意識」，缺了就擋不住 healthy-user bias。
- ⬛ **10. PSM 參數寫清楚**：1:1、greedy nearest-neighbor、不放回、caliper = 0.1 × logit PS 的 SD。
  （這正是 TriNetX 內建演算法的預設行為。）
- ⬛ **11. 配對後所有 SMD < 0.1**，並附配對前後對照表。

### 分析與穩健性
- ⬛ **12. ITT causal contrast**，Cox HR + 95% CI + KM 累積發生率。**不可只報 p 值。**
- **13. 比例風險假設檢定**（Schoenfeld 殘差），平台結果頁有這個 p 值。
- ⬛ **14. Lag period 敏感度分析**——排除 index 後 6 個月／12 個月內發生的事件，處理反向因果。
  長潛伏期結果（癌症、失智）必做。
- ⬛ **15. 競爭風險**——Fine–Gray subdistribution hazard，或至少把全因死亡當 outcome 跑一次。
- ⬛ **16. 至少兩種以上的穩健性檢驗**，從下列挑：
  - IPTW（ATE，保留全體）／ PSM（ATT，配對後）雙軌並陳
  - E-value（點估計與 CI 界限各一）
  - **負對照結果（negative control outcome）**——選理論上與暴露無關的結果；
    若也看到保護效果，代表是 healthy-user bias 而非真實效應。**這招最能說服審稿人。**
  - 把 index 的日曆年份納入 PS model 重新配對（處理 calendar-time bias）
  - 完整個案分析（連續變項缺值率高時）
  - 暴露定義改以 RxDrug / NDC 層級重新界定

### 報告
- **STROBE**（通用）＋ **RECORD**（常規蒐集健康資料的延伸）＋ **TARGET**（target trial emulation
  報告指引，BMJ 2025）
- 必附：Protocol Summary 表、完整 Code List（含編碼系統、時間窗、是否含當天）
- IRB 狀態（多數寫 not Human Subjects Research, exempt）
- 資料擷取日期與分析日期分開寫

### 可行性：配對前先算事件數
檢定力看事件數，不看人數。1:1 配對、雙尾 α 0.05、檢定力 80% 時，兩組合計需要（Schoenfeld 公式）：
HR 0.5→66、0.6→121、0.7→247、0.8→631、0.9→2,829 件。可看出的最小 HR ＝ exp(−5.6 ÷ √合計事件數)。
- 先寫停止標準再查件數；配對前只看兩組合計，不比較兩組高低。
- 平台把 1–10 人顯示為 10，兩組都顯示 10 時不可解讀。
- 事件少又不顯著時，不可寫成「沒有差別」，要報 CI 能排除多大的差異。

---

## 3. 方法段落可直接改寫的句型

**PSM**
> Propensity score matching was carried out using a 1:1 greedy nearest-neighbor approach,
> with each subject matched once and without replacement, and applying a caliper width set
> of 0.1 of the standard deviation of the logit-transformed propensity score.

**平衡**
> After matching, all covariates were well balanced (all standardized mean differences < 0.1).

**雙軌估計**
> Nonrandomized treatment assignment was addressed using two complementary approaches:
> propensity-score matching, estimating the average treatment effect among treated individuals
> (ATT), and inverse probability of treatment weighting (IPTW), estimating the average
> treatment effect in the full cohort (ATE).

**追蹤與審查**
> Eligible participants entered follow-up at the index date and were observed until the
> earliest occurrence of the incident outcome, death, loss to follow-up, or N years after
> the index date.

**反向因果**
> To address the possibility of reverse causality, we carried out sensitivity analyses
> excluding patients who developed the outcome within the first 6 months and, separately,
> within the first 12 months after treatment initiation.

**比例風險假設**
> The proportional hazards assumption was formally evaluated using the Schoenfeld residuals
> test and was satisfied (p = X).

**未測量混淆**
> We calculated the E-value to quantify the potential influence of unmeasured confounding.

---

## 4. 三層存取環境，決定能做哪些分析

**動手前必問使用者：貴院的 TriNetX 合約是哪一層？特別是「有沒有 LUCID」。**
這個答案決定題目的方法學天花板，也決定能投什麼等級的期刊。

| 層級 | 環境 | IPTW / Fine–Gray |
| --- | --- | --- |
| **1. TriNetX LIVE 網頁介面** | 點選式 Analytics | ❌ |
| **2. TriNetX LUCID** | Trusted Research Environment，在平台內跑 R / Python / SQL，**資料不出站** | ✅ |
| **3. Dataworks／資料下載** | row-level 去識別化資料下載到本機 | ✅（需合約＋IRB） |

TriNetX 官方說明：patient-level data 無法從 TriNetX application 直接下載，
但可在 LUCID notebook 環境中分析。**所以 IPTW / Fine–Gray 不是非得「拿到原始資料」不可，
有 LUCID 就能做。** Ann Oncol 那篇（PMID 42252247）走的是第 3 層。

### 投稿等級的現實對照
- **Ann Oncol / Nat Commun 等級**：幾乎都用了 IPTW 或 Fine–Gray → 需要第 2 或第 3 層。
- **JAMA Netw Open / eClinicalMedicine 等級**：**相當多是純平台（第 1 層）分析**，
  PSM + KM + Cox + 分層即可。這不是退而求其次，JAMA Netw Open 的 IF 約 10。

### 只有第 1 層時的五項補強（取代 IPTW / Fine–Gray）
1. **負對照結果** —— 平台內做得到，對 healthy-user bias 的說服力**比 IPTW 更強**。
   IPTW 與 PSM 用同一組共變項，控制的是同一批已測量混淆；負對照直接檢驗未測量偏差。
2. 多個 lag period（6 個月、12 個月各跑一次）
3. 全因死亡當獨立 outcome —— 不是 Fine–Gray，但能回答競爭風險是否造成假象
4. 改變共變項組合或 caliper 重新配對
5. 多重分層，並說明效應方向是否一致

缺 IPTW 就在 Limitation 誠實寫出來，**不要假裝有做**。

### 逐項對照

| 分析 | 第 1 層介面內可做 | 說明 |
| --- | --- | --- |
| 世代建構、ICD/RxNorm 編碼 | ✅ | Query Builder |
| ≥2 次處方 | ✅ | Add number of instances |
| 1:1 PSM + caliper 0.1 | ✅ | 內建就是這個演算法 |
| SMD 平衡表 | ✅ | |
| KM、Cox HR、log-rank、PH 假設檢定 | ✅ | Compare Outcomes |
| 多個 outcome 同時跑 | ✅ | outcome 之間只能 OR，不能 AND |
| 分層分析 | ✅ | 各層重建 cohort，會重新配對 |
| Lag period | ✅ | outcome 時間窗起點設 180／365 天 |
| E-value | ⚠️ | 介面沒有，但只需要 HR，手算即可 |
| **IPTW** | ❌ | 需 LUCID 或下載資料 |
| **Fine–Gray 競爭風險** | ❌ | 需 LUCID 或下載資料 |
| **日曆年份納入 PS model** | ❌ | 共變項只能選系統既有臨床項目 |
| **自訂合併變項** | ❌ | 無法把 E10+E11+E13 合成一個變項 |

**只有第 1 層時的方法段落寫法：**
PSM 主分析 ＋ 分層 ＋ 各別 outcome ＋ lag period ＋ **負對照結果** ＋ E-value，
並寫明 "analyses were performed using the TriNetX built-in analytics platform"。

### 其他平台硬性限制
- 時間解析度只到「日」，所有時間關係務必明寫**含不含當天**。
- BMI ≥50 的 ICD 碼被平台歸為敏感資料，無法取用。
- 易受傷害族群可在 Query 看人數，但**不能進 Analytics**。
- Study 只能分享給同機構帳號；跨院協作靠 Code List 重建。

---

## 5. 近期高分 TriNetX 文獻（2025-01 ~ 2026-10，共 47 篇）

依方法學價值排序的重點篇目。完整 47 篇清單用第 6 節查詢重跑。

### 最新加入（每日自動更新）
| 論文 | 期刊 年 | PMID | 方法學要點 | 加入日期 |
| --- | --- | --- | --- | --- |
| CV outcomes of GLP-1 RAs vs DPP-4i in diabetes, dialysis-dependent ESKD and HF (target trial emulation) | Nat Commun 2026 | 42669711 | TTE + active comparator（GLP-1 RA vs DPP-4i，新使用者）；TriNetX federated EHR network；PSM；主結果為缺血性 CV 事件＋心衰竭惡化複合終點（HR 0.72），另含死亡與含死亡複合終點；預設次族群、多變項模型、摘要稱有「廣泛敏感度分析」但未列細項（lag／Fine–Gray／E-value／負對照摘要皆未提）；摘要未提 R／LUCID。| 2026-10-13 |
| Esketamine combined with SSRI or SNRI for treatment-resistant depression | JAMA Psychiatry 2025 | 40172868 | 回溯世代，TriNetX global network（>90 院、20 國）；兩組各 27,740 人，摘要稱以年齡、性別做 PSM；5 年時間窗；Kaplan–Meier ＋ risk ratio／odds ratio（未報 HR）；摘要未提敏感度分析——像是純平台分析，事件率低，可當「審稿會挑剔」的反例 | 2026-10-13 |
| Psychiatric, neurological, and somatic comorbidities in intermittent explosive disorder | JAMA Psychiatry 2025 | 39841469 | 描述性共病 mapping：TriNetX Research Network（2024-01-31 資料）；IED 30,357 人 vs 人口學配對對照（非 PSM）；Cox 模型估 aHR；平均追蹤 4.8 年；摘要未提敏感度分析，像是純平台分析 | 2026-10-13 |

### 方法學範本首選
| 論文 | 期刊 | PMID | 值得學的 |
| --- | --- | --- | --- |
| GLP-1 RA use and cancer risk in obese nondiabetic adults | Ann Oncol 2026 | 42252247 | **最完整的範本**：TTE + PSM + IPTW + Fine–Gray + E-value + 雙 lag period + calendar-time 調整 |
| Finerenone vs spironolactone in CKD and T2D: target trial emulation | Nat Commun 2025 | 41173939 | TTE 框架寫法、active comparator 選擇論證 |
| Effectiveness of tirzepatide in HFpEF: target trial emulation | Nat Commun 2025 | 40368924 | TTE + 心衰竭結果定義 |
| GLP-1 RAs and risk of tuberculosis in T2D | Nat Commun 2026 | 42768061 | 感染症結果、免疫相關混淆處理 |
| Valproate and infertility in men with epilepsy or bipolar disorder | Nat Commun 2025 | 40954165 | 精神科用藥 active comparator |

**方法學新證據（2026-12-24 補，摘要皆已讀）**
| 主題 | 期刊 | PMID | 重點 |
| --- | --- | --- | --- |
| TriNetX 論文中不可能的 index event | Eur J Epidemiol 2026 | 41721987 | 13 篇宣稱 pseudo-index，8 篇僅用平台；7 個 AI 工具中 6 個給錯誤建議（投書回應 41721994，未讀到全文） |
| TTE 與 RCT 一致性統合分析 | BMJ 2026 | 42156120 | 更正後：106 對，r 0.58（0.43–0.69），ROR 0.97（0.92–1.03）；貼近設計 62 對 r 0.83。PubMed 摘要仍是更正前數字 |
| 心衰竭 TTE 偏差評估 | Nat Commun 2026 | 42443168 | PSM、IPTW、TMLE、Transformer 都未重現 RCT；適應症干擾強時方法救不了設計 |
| CKD ICD-10 驗證（TriNetX US） | BMJ Health Care Inform 2026 | 42869612 | ≥3 期：敏感度 64.1%、特異度 95.6%、PPV 73.8%；限定時間 PPV 約 96% |
| 急診就診 TriNetX vs NHAMCS | Am J Emerg Med 2026 | 43072056 | 住院 8.8% vs 11.5%；床邊處置記錄較少、藥物記錄較多 |
| TriNetX 衰弱指數 | Arch Gerontol Geriatr 2026 | 43223085 | 30 組診斷碼；≥65 歲研究可納入配對 |

**方法學綜論（非原著，但值得先讀）**
A comprehensive review of methodologies and application to use the real-world data and
analytics platform TriNetX — PMC11931024。系統整理 TriNetX 的資料結構、分析選項與方法學陷阱。

### 神經精神結果相關
| 論文 | 期刊 | PMID | 備註 |
| --- | --- | --- | --- |
| **SGLT2 inhibitors vs metformin for delirium prevention in T2D** | **Diabetes Care 2025** | **40435363** | active comparator 的 delirium 結果研究 |
| Neurodegeneration and stroke after semaglutide and tirzepatide | JAMA Netw Open 2025 | 40663350 | GLP-1 神經學結果 |
| Association of sleep duration with Alzheimer's disease and cognition | Alzheimers Dement 2026 | 42417271 | 失智結果定義 |
| GLP-1 RAs, mortality, and CV outcomes in serious mental illness | JAMA Psychiatry 2026 | 42647034 | 精神科族群 GLP-1 |
| Mapping 2-year psychiatric and neurologic risks after infections | JAMA Psychiatry 2026 | 42455558 | 多結果 mapping 設計 |

### 其他高分（依期刊）
- **JAMA**：42669054（cardiac amyloidosis PET/CT）、42663420（ECG 深度學習）
- **JAMA Neurol**：42606848（抗癲癇藥 + DOAC 安全性）、40892397（DMPA 與腦膜瘤）、40658395（GLP-1 與 IIH）
- **JAMA Netw Open**：42658493、42496972、42446878、42384383、42213438、42172027、42113513、41854614、41665904、41370077、41259026、40788647、40587132、40577010
- **JAMA Cardiol**：41205147（acoramidis）、40928765（ATTR 族群差異）
- **eClinicalMedicine**：42701458、42564795、42542620、42317790、41583363、41438971、41079020、40656648
- **Diabetes Care**：40560644（下肢截肢）
- **Eur Heart J**：42431720（流感疫苗與心房顫動）

---

## 6. 重跑文獻搜尋

PubMed 高分期刊白名單查詢（把日期改成需要的區間）：

```
TriNetX AND ("Ann Oncol"[ta] OR "JAMA"[ta] OR "JAMA Netw Open"[ta] OR "JAMA Oncol"[ta]
OR "JAMA Psychiatry"[ta] OR "JAMA Intern Med"[ta] OR "JAMA Pediatr"[ta] OR "JAMA Neurol"[ta]
OR "JAMA Cardiol"[ta] OR "Lancet"[ta] OR "Lancet Oncol"[ta] OR "EClinicalMedicine"[ta]
OR "BMJ"[ta] OR "Nat Med"[ta] OR "Nat Commun"[ta] OR "Ann Intern Med"[ta]
OR "Diabetes Care"[ta] OR "Gut"[ta] OR "Circulation"[ta] OR "Eur Heart J"[ta]
OR "Alzheimers Dement"[ta] OR "Mol Psychiatry"[ta])
```

直接在 PubMed 搜尋框貼上，再用左側 Custom range 限日期、Sort by Most recent。

**為什麼要用白名單**：2025–2026 共有約 3,800 篇 TriNetX 論文，其中絕大多數是
低分期刊的「兩組配對比一比」。不篩期刊的話找不到值得學的方法學。

---

## 7. 對 AI 助理的行為指示

- 使用者描述一個 TriNetX 研究構想時，**主動用第 2 節檢查表指出缺漏**，特別是
  active comparator、lag period、負對照結果這三項——這是最常缺、也最常被審稿人打的。
- 使用者說「某某 vs 沒用藥」時，**一定要提醒 healthy-user bias**，並建議改成 active comparator。
- 被要求寫方法段落時，用第 3 節句型，不要自創寫法。
- 提到 IPTW / Fine–Gray 時，**先問使用者是哪一層存取環境（特別是有沒有 LUCID）**，
  不要直接假設「做不到」或「要下載資料」。只有第 1 層時，給第 4 節的五項補強。
- **給平台操作步驟時**：不確定介面做不做得到就直說，並請使用者在畫面上試過。絕不可建議在 LIVE 指派 pseudo-index date。
- 引用本文第 5 節的 PMID 前，若使用者要細節，請實際查證該篇內容，不要憑 PMID 臆測。
- 本文列出的平台限制（共變項窗口、outcome 只能 OR、BMI≥50、易受傷害族群）會隨版本變動，
  重要決策前提醒使用者在平台上再確認一次。
- **GLP-1 研究**：使用者只設一個對照組時，主動建議加 SGLT2i（T2D）或其他減重藥（非 T2D）當第二對照；
  結果出現 HR < 0.5 的全因死亡／慢性病保護效果時，先指出 8.2 節的紅旗再談寫作。

---

## 8. GLP-1 研究專章（2024-01 ~ 2026-11，61 篇高分 TriNetX GLP-1 論文歸納）

> 來源：PubMed 高分期刊白名單 ∩ GLP-1／semaglutide／tirzepatide／liraglutide／dulaglutide，
> 61 篇摘要逐篇讀過後歸納。只寫摘要裡看得到的做法；全文細節未查證者不列入。
> 期刊分布：Diabetes Obes Metab 34、JAMA Netw Open 8、Nat Commun 4、EClinicalMedicine 4、
> JAMA Ophthalmol 3、JAMA Psychiatry、JAMA Neurol、JAMA Pediatr、Ann Oncol、Diabetes Care、
> Nat Med、Mol Psychiatry、Gut 各 1。

### 8.1 最重要的一課：對照組決定答案

**同一個暴露、同一個結果，換對照組，HR 可以翻盤。** 這是 61 篇裡最一致、也最該內化的發現：

| 結果 | vs DPP-4i／非使用者 | vs SGLT2i | PMID |
| --- | --- | --- | --- |
| 失智症（≥50 歲 T2D） | DPP-4i：**HR 0.76** | **HR 1.53（反向）** | 41424236 |
| 全因死亡（BMI<27 T2D） | DPP-4i：HR 0.61 | HR 0.89（NS） | 42642357 |
| 乳癌死亡 | insulin/metformin：HR 0.09 | NS | 42113513 |
| 葡萄膜炎 | 非使用者：RR 0.48 | **RR 1.17（反向）** | 40875223 |
| 心理社會 | 生活型態介入：HR 0.74 | metformin：NS | 42736027 |

**怎麼用：**
- **T2D 族群的對照組強度排序**（由嚴到鬆）：**SGLT2i** ＞ DPP-4i ＞ sulfonylurea（glipizide）＞ metformin ＞ basal insulin ＞ usual care／非使用者。
  SGLT2i 同樣是新藥、同樣有心腎保護、處方族群最像，是**壓力測試對照組**。
  DPP-4i 是血糖、體重都中性的經典對照。Insulin 族群病得較重，會灌水保護效果。
- **非糖尿病肥胖族群**：其他減重藥（naltrexone-bupropion、phentermine-topiramate、orlistat）＞ 飲食／運動衛教 ＞ 減重手術（不同介入強度）＞ 非使用者。
- **高分論文多半同時跑 ≥2 個對照組，各自獨立配對**：Nat Med 2024 semaglutide 自殺意念（vs 3 種）、Nat Commun 2026 結核（vs 4 種：SU、metformin、DPP-4i、SGLT2i）、EClinMed 2024 神經精神（vs sitagliptin、empagliflozin、glipizide）。
- **作者自己承認的範例**（42642357）："the lower all-cause mortality association versus DPP-4i and usual care, absent versus SGLT2i, should be interpreted cautiously as **likely reflecting residual confounding**." ← 這種誠實寫法是加分，不是扣分。

### 8.2 紅旗：保護效果大得不合理

HR 0.09（乳癌死亡）、0.23（肥胖者全因死亡 vs 未用藥）、RR 0.16（AMD）、0.31（tirzepatide vs 減重手術死亡）——
**沒有任何藥能把死亡率降 77–91%**。這幾乎一定是 healthy-user bias、immortal time bias 或對照組病得較重。
**看到自己的結果 HR < 0.5 而結果是全因死亡或慢性病時，先懷疑設計，再考慮投稿。**
這些論文雖然刊出了，審稿意見與 comment 幾乎都在打這一點。

### 8.3 GLP-1 研究的設計要點

**族群切分**
- ⬛ **糖尿病與非糖尿病一定要分開分析。** 適應症不同、劑量不同、混淆結構不同，而且**效應常常不一樣**：
  脆弱性骨折 T2D HR 0.91 vs 非 T2D HR 1.13（交互作用 p<.001，42496972）；
  semaglutide 骨骼結果 T2D 有、非 T2D 無（42010367）。
- 年齡切點依結果而定：失智／帕金森 ≥50 歲；AMD ≥55–60 歲；青少年 12–18 歲。

**New-user 與 washout**
- 12 個月 washout 最常見（42420795、41424236）；最嚴格的寫法是「前一年沒有用過 GLP-1RA、DPP-4i、SGLT2i 任一種」——**比較組的藥也要 washout**。
- 帕金森研究排除「任何既往降血糖藥」，做成純初次治療比較（41582696）。

**暴露定義**
- ≥2 次處方（42113513、Ann Oncol）；更嚴格是「≥2 次且間隔 6 個月」（40788647）。
- 以「暴露替代定義」當敏感度分析（40368924 tirzepatide HFpEF）。
- 分藥物分析：semaglutide、tirzepatide 對 liraglutide、dulaglutide 常不一致（AUD：前兩者顯著、後兩者不顯著，41058240）——**不要只報「GLP-1RA 類」**。
- 排除或審查**換藥者（crossover）**：42647034 "censoring at crossover"；41891334 排除換到對照藥者。

**日曆時間對齊（GLP-1 特有的大坑）**
- tirzepatide T2D 2022-05、肥胖 2023-11 才上市；semaglutide 有缺藥期。
  比較 tirzepatide vs semaglutide 時**兩組 index 期間要限制在同一段**（41891334：2023-11 ~ 2024-08；39133485：2022-06 ~ 2023-06）。
- **追蹤時間不對等是常見破綻**：GLP-1 組中位追蹤 1.11 年 vs 對照 2.56 年（42186202）；392 vs 564 天（40874398）。
  新藥組追蹤短 → 長潛伏期結果看不到。**一定要報兩組追蹤時間**，差太多就改用固定追蹤期或 landmark。

**共變項（GLP-1 必配）**
- **數值型 BMI 與 HbA1c**（不只 ICD 碼；42098901、40875223），eGFR、既往減重藥、減重手術狀態（`Z98.84`）、心血管病史、其他降血糖藥。
- 有研究配到 **215 個共變項**（42010367）——TriNetX 平台允許大量共變項，不必客氣。
- 精神／神經結果要配精神科用藥與社經、醫療可近性診斷（JAMA Pediatr 39401009）。

**時間窗（處理反向因果與「早期效應」）**
- 結果從 day 30 開始算（42736027：30–1095 天）。
- 事件從用藥後 6 個月才開始累計（42092242 T1D）。
- **Landmark 分段**：Year 1（day 31–365）＋ Year 2（day 366–730）（42420795）；30／180 天 landmark（42875725）；6／12 個月 landmark（42113513）。
- **時間分層 ≤5、5–10、>10 年**（41582696 帕金森：整體 NS，5–10 年 HR 0.56）。
- 多個追蹤期同時預先設定（1、4、10 年；42647034 JAMA Psychiatry）。

### 8.4 GLP-1 特有的驗證技巧（介面內做得到）

- ⬛ **陽性對照結果：腸胃道症狀。** GLP-1 必然增加 GI 症狀；若你的資料也看到 GI 症狀上升（JAMA Pediatr：HR 1.41），
  就證明暴露分類是真的抓到「有在用藥的人」。**這是 GLP-1 研究最漂亮的內部效度證據，幾乎零成本。**
- ⬛ **陰性對照結果**：上呼吸道感染（JAMA Pediatr 39401009）；EClinMed 2024 用多個 NCO；
  皮膚癌研究用 **NCO calibration** 校正後，NMSC 的邊緣訊號消失（42521622）——示範了負對照如何救你不發錯誤結論。
- 陽性／陰性**暴露**對照（41582696、42842950）。
- **多重比較校正**：一次看 22 個神經精神結果的 EClinMed 2024 做了 multiple-testing correction；
  42420795 主動說明 "nominally higher… should be interpreted cautiously given multiple comparisons"。

### 8.5 效應修飾與機轉（加分項）

- **效應修飾用「各層獨立配對」＋ ratio of hazard ratios**（42875725：PAD 有無，RHR 0.21）。
- 報**交互作用 p 值**（42496972、39133485）。
- **中介分析：效果是不是只靠減重？**（42496972：time-varying mediation by BMI 與 HbA1c，直接效應 HR 0.81 仍在）
  → 這是 GLP-1 研究審稿人最愛問的問題。**需要 line-level 資料**（該篇明寫 "queried… to generate a line-level analytic dataset"）。
  只有 LIVE 時的替代：以 BMI 變化分層、或對照組選同樣能減重的藥（tirzepatide vs semaglutide、GLP-1 vs 減重手術）。
- **外部驗證**：自家醫院 EHR 主分析 ＋ TriNetX 驗證（41424236 Penn）；或 TriNetX 主分析 ＋ 外部多中心資料（39003287）。
- **族群複製**：肥胖族群主分析，T2D 族群複製（Nat Med 2024、Mol Psychiatry 2024 同一團隊的標準結構）。

### 8.6 結果呈現

- 報**絕對風險差（含 CI）與 NNT**：42496972 NNT 126；42647034 ARD −1.54 個百分點。
- 誠實區分相對與絕對：42842950 "lower relative hazard **without evidence of a difference in absolute risk**"（ARD 的 CI 跨 0）。
- 用 "**hypothesis-generating**" 定位（42875725）——對 HR 很漂亮但機轉薄弱的發現特別適用。
- **RR 輸出是純 LIVE 平台分析的特徵**（TriNetX Compare Outcomes 直接給 risk ratio）：
  42259622、41129133、40875223、40658395 都用 RR，仍刊在 JAMA Ophthalmol／JAMA Neurol。
  → **LIVE 只有第 1 層也能上 JAMA 子刊**，前提是臨床問題夠新、設計夠乾淨。

### 8.7 GLP-1 研究設計速查清單

- [ ] 糖尿病／非糖尿病分開
- [ ] 至少一個對照組是 **SGLT2i**（T2D）或**其他減重藥**（非 T2D）；最好 ≥2 個對照，各自配對
- [ ] 12 個月 washout，且**對照藥也 washout**
- [ ] ≥2 次處方；分藥物（semaglutide／tirzepatide 分開報）
- [ ] 兩組 index 期間對齊上市與缺藥時間；報兩組追蹤時間
- [ ] 共變項含數值 BMI、HbA1c、eGFR、既往減重藥／手術
- [ ] Day 30 起算或 landmark；長潛伏期結果做時間分層
- [ ] **GI 症狀陽性對照 ＋ 至少一個陰性對照結果**
- [ ] 多結果時做多重比較說明
- [ ] 報 ARD／NNT；HR < 0.5 的全因死亡或慢性病結果先自我懷疑
- [ ] 審稿人必問「是不是只靠減重」：準備中介分析或同樣減重的對照組
