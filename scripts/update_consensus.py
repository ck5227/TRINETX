#!/usr/bin/env python3
"""
毒物處置：爭論與共識 — 資料更新程式

對每個毒物主題，到 PubMed 找「正式共識文件」（指引、立場聲明、共識會議、EXTRIP 建議等），
列出最新的幾篇，連同人工整理的爭論點與 tox.tw 對應連結，寫成 data/consensus.json。
只列處置上仍有爭論的題目。共識文件清單完全來自 PubMed 搜尋結果，不是人工挑選；因此會有漏網與誤收，頁面上有說明。

要增刪主題：改下面的 TOPICS。
  cq  = 用來找共識文件的主題查詢（主題詞限定在標題，避免抓到不相干的指引）
  aha = True 表示美國心臟學會的中毒急救指引涵蓋這個題目
  tw  = tox.tw 的專頁路徑或首頁錨點（#card-xxx）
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
OUT = ROOT / "data" / "consensus.json"
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
YEARS = 15
MAX_DOCS = 8

# 什麼算「共識文件」：PubMed 的文獻類型標記，或標題明講是共識／指引／立場聲明。
# 排除評論、信函、勘誤與病例報告。
CONSENSUS = ('(guideline[pt] OR "practice guideline"[pt] OR "consensus development conference"[pt]'
             ' OR consensus[ti] OR "position statement"[ti] OR "position paper"[ti] OR guideline[ti] OR guidelines[ti]'
             ' OR "clinical policy"[ti] OR "clinical practice update"[ti] OR "recommendations from"[ti]'
             ' OR recommendations[ti] OR EXTRIP[ti])'
             ' NOT (comment[pt] OR letter[pt] OR "published erratum"[pt] OR "case reports"[pt] OR editorial[pt])')

# 標題裡代表「中毒」的字
P = '(poisoning[ti] OR poisoned[ti] OR overdose[ti] OR toxicity[ti] OR intoxication[ti] OR intoxications[ti])'

# 美國心臟學會的中毒急救指引不會把個別毒物寫在標題，所以用標題精確搜尋，掛在它實際涵蓋的題目上（aha=True）。
AHA = ('("American Heart Association"[ti] AND poisoning[ti] AND "focused update"[ti])'
       ' OR ("Special Circumstances"[ti] AND Resuscitation[ti] AND "American Heart Association"[ti] AND 2025[dp])')

# 還沒被 PubMed 標上文獻類型的評論與回覆，用標題開頭擋掉
SKIP_TITLES = ("comment on", "authors' reply", "author reply", "reply to", "response to", "correction", "erratum", "in reply")

T = lambda title, issue, cq, tw, aha=False: dict(title=title, issue=issue, cq=cq, tw=tw, aha=aha)  # noqa: E731

TOPICS = [
    T("腸胃道除污：活性碳、洗胃、全腸道灌洗",
      "2026 年國際共識把活性碳的時間放寬：許多毒物在服用後 6 小時內經個別評估仍適合，持續吸收時可以更晚；鋰、鐵、鉛、甲醇、乙二醇、metformin 等則不適用。仍有爭論的是證據多為志願者與觀察性資料、是否為了給活性碳而插管，以及洗胃還有沒有角色。",
      '"activated charcoal"[ti] OR "gastrointestinal decontamination"[ti] OR "gastric lavage"[ti] OR "whole bowel irrigation"[ti]',
      "#decontamination"),
    T("Acetaminophen 中毒",
      "兩袋或短療程 NAC 是否與傳統三袋等效、何時可提早停藥、大量中毒是否加 fomepizole 或透析，各中心作法不同。",
      f'(acetaminophen[ti] OR paracetamol[ti]) AND {P}',
      "acetaminophen/"),
    T("水楊酸中毒",
      "以血中濃度、酸鹼狀態還是臨床表現決定透析；插管是否加速惡化、如何避免。",
      f'(salicylate[ti] OR salicylates[ti] OR aspirin[ti]) AND {P}',
      "salicylates/"),
    T("有毒醇類：甲醇與乙二醇",
      "有 fomepizole 後是否還需要透析、以什麼指標決定，各指引不同。",
      f'(methanol[ti] OR "ethylene glycol"[ti] OR "toxic alcohol"[ti] OR "toxic alcohols"[ti]) AND {P}',
      "methanol/"),
    T("鈣離子阻斷劑／乙型阻斷劑中毒",
      "高劑量胰島素、升壓劑與體外循環的先後順序，主要靠觀察性資料與專家共識。",
      f'("calcium channel blocker"[ti] OR "calcium channel blockers"[ti] OR "calcium-channel blocker"[ti] OR "beta-blocker"[ti] OR "beta-blockers"[ti] OR "beta blocker"[ti] OR "beta blockers"[ti] OR "β-blocker"[ti] OR "β-blockers"[ti]) AND {P}',
      "ccb-betablocker/", True),
    T("Digoxin／強心配醣體中毒",
      "Fab 的適應症與劑量（足量或低劑量滴定）、慢性中毒是否受益、血鉀門檻。",
      f'(digoxin[ti] OR digitalis[ti] OR "cardiac glycoside"[ti] OR "cardiac glycosides"[ti]) AND {P}',
      "digoxin/", True),
    T("三環抗憂鬱劑／鈉通道阻斷劑中毒",
      "碳酸氫鈉的起始門檻與終點、何時改用高張食鹽水、lipid emulsion 或體外循環。美國毒物中心主任的調查（30 人回覆）中，建議給碳酸氫鈉的 QRS 門檻中位數是 120 毫秒，1997 年是 100 毫秒。",
      f'("tricyclic antidepressant"[ti] OR "tricyclic antidepressants"[ti] OR "sodium channel"[ti]) AND {P}',
      "tca/", True),
    T("Lipid emulsion（脂肪乳劑）",
      "局部麻醉藥中毒以外的適應症證據以病例報告為主，可能干擾檢驗與體外循環。",
      f'(("lipid emulsion"[ti] OR "lipid resuscitation"[ti] OR "intravenous lipid"[ti]) AND ({P} OR "local anesthetic"[ti] OR "local anaesthetic"[ti])) OR "local anesthetic systemic toxicity"[ti]',
      "local-anesthetics/", True),
    T("Lithium 中毒",
      "以血中濃度、腎功能還是神經症狀決定透析；急性與慢性中毒的門檻是否該不同。2026 年 23 家醫院的觀察性研究（548 次中毒）發現，有沒有照 EXTRIP 建議透析，60 天神經後遺症與住院死亡沒有顯著差異，但病情較重的人較常透析，不能當成透析無效。",
      f'lithium[ti] AND {P} NOT (marine[ti] OR organisms[ti] OR reproductive[ti] OR aquatic[ti] OR batteries[ti])',
      "lithium/"),
    T("Valproic acid 中毒",
      "L-carnitine 是否改善高血氨與預後、何時需要透析。",
      f'("valproic acid"[ti] OR valproate[ti]) AND {P}',
      "valproic-acid/"),
    T("Bupropion 中毒",
      "觀察多久才安全、緩釋劑型如何處置、嚴重心毒性是否及早上體外循環。",
      f'bupropion[ti] AND {P}',
      "bupropion/"),
    T("Metformin 相關乳酸中毒",
      "以乳酸、pH 還是腎功能決定透析，建議主要來自病例系列。",
      f'metformin[ti] AND ({P} OR "lactic acidosis"[ti])',
      "#card-metformin"),
    T("Benzodiazepine 過量與 flumazenil",
      "誘發癲癇的風險是否被高估、哪些病人可安全使用。",
      f'((benzodiazepine[ti] OR benzodiazepines[ti]) AND {P}) OR flumazenil[ti]',
      "antidote/", True),
    T("鴉片類過量與 naloxone",
      "Fentanyl 時代是否需要更高劑量 naloxone、觀察多久、如何避免誘發性戒斷。",
      '((opioid[ti] OR opioids[ti]) AND (overdose[ti] OR poisoning[ti]) AND (naloxone[ti] OR management[ti] OR resuscitation[ti] OR "emergency department"[ti] OR prehospital[ti])) OR (naloxone[ti] AND (dosing[ti] OR dose[ti]))',
      "#card-opioid", True),
    T("酒精戒斷",
      "Phenobarbital 是否優於或應併用 benzodiazepines，研究多為回溯性。",
      '"alcohol withdrawal"[ti]',
      "#card-alcohol-withdrawal"),
    T("大麻劇吐症候群",
      "Haloperidol、droperidol 與外用 capsaicin 的效益來自小型試驗，劑量與比較尚無定論。",
      '"cannabinoid hyperemesis"[ti] OR "cannabis hyperemesis"[ti] OR ("GRACE-4"[ti])',
      "#card-chs"),
    T("有機磷中毒",
      "Oxime 是否降低死亡率、atropine 的滴定終點與劑量方案。",
      f'(organophosphate[ti] OR organophosphates[ti] OR organophosphorus[ti] OR "acetylcholinesterase inhibiting"[ti]) AND ({P} OR agents[ti])',
      "organophosphate/", True),
    T("巴拉刈中毒",
      "免疫抑制治療（cyclophosphamide 合併類固醇）與血液灌流的效益，各研究結論不一致。",
      f'paraquat[ti] AND {P}',
      "#card-paraquat"),
    T("固殺草（glufosinate）中毒",
      "哪些指標能早期預測遲發性意識障礙與呼吸衰竭。",
      f'glufosinate[ti] AND {P}',
      "#card-glufosinate"),
    T("一氧化碳中毒",
      "高壓氧對預防遲發性神經後遺症的效益，隨機試驗結論不一；適應症、療程次數與時間窗沒有共識。",
      f'"carbon monoxide"[ti] AND {P}',
      "#card-co"),
    T("毒蛇咬傷",
      "抗蛇毒血清劑量多依經驗；是否常規給預防性抗生素、何時手術介入，區域差異大。",
      '(snakebite[ti] OR snakebites[ti] OR "snake bite"[ti] OR "snake bites"[ti] OR envenomation[ti] OR envenomations[ti] OR envenoming[ti]) AND (management[ti] OR treatment[ti] OR guideline[ti] OR guidelines[ti] OR antivenom[ti])',
      "#card-snakebite"),
    T("體外循環（ECMO）用於中毒",
      "存活率看似不錯，但全是觀察性資料，選案偏差大；啟動時機沒有共識。",
      f'(ECMO[ti] OR "extracorporeal membrane oxygenation"[ti] OR "extracorporeal life support"[ti]) AND {P}',
      "#ecmo-role", True),
]


def get(endpoint: str, **params) -> dict:
    url = EUTILS + endpoint + "?" + urllib.parse.urlencode(
        {"tool": "trinetx-radar", "email": "noreply@example.com", "retmode": "json", **params})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                data = json.loads(r.read())
            time.sleep(0.36)
            return data
        except Exception as exc:
            wait = 3 * (attempt + 1)
            print(f"  重試（{exc}），{wait}s", file=sys.stderr)
            time.sleep(wait)
    raise SystemExit("PubMed 連線失敗，保留舊資料不更新")


def verify_toxtw() -> set[str]:
    """確認 tox.tw 的專頁與首頁錨點都還在；連不上時不判斷。"""
    try:
        with urllib.request.urlopen("https://tox.tw/", timeout=30) as r:
            home = r.read().decode("utf-8", "replace")
        with urllib.request.urlopen("https://tox.tw/sitemap.xml", timeout=30) as r:
            sitemap = r.read().decode("utf-8", "replace")
    except Exception as exc:
        print(f"  無法連到 tox.tw（{exc}），略過連結驗證", file=sys.stderr)
        return set()
    bad = set()
    for path in {t["tw"] for t in TOPICS}:
        ok = (f'id="{path[1:]}"' in home) if path.startswith("#") else (f"https://tox.tw/{path}<" in sitemap)
        if not ok:
            bad.add(path)
            print(f"  tox.tw 連結失效：{path}", file=sys.stderr)
    return bad


def main() -> None:
    try:
        prev = json.loads(OUT.read_text(encoding="utf-8"))
    except Exception:
        prev = {}
    today = dt.date.today().isoformat()
    seen = {d["p"] for t in prev.get("topics", []) for d in t.get("docs", [])}
    same_day = prev.get("generated") == today
    prev_new = {d["p"] for t in prev.get("topics", []) for d in t.get("docs", []) if d.get("n")}
    dead = verify_toxtw()

    out = []
    aha_ids = get("esearch.fcgi", db="pubmed", term=AHA, retmax=3, sort="pub_date")["esearchresult"].get("idlist", [])
    print("AHA 中毒急救指引 PMID：", aha_ids)
    for i, t in enumerate(TOPICS, 1):
        term = f"({t['cq']}) AND {CONSENSUS}"
        res = get("esearch.fcgi", db="pubmed", term=term, retmax=MAX_DOCS, sort="pub_date",
                  reldate=int(365.25 * YEARS), datetype="pdat")["esearchresult"]
        ids, total = res.get("idlist", []), int(res.get("count", 0))
        if t["aha"]:
            extra = [x for x in aha_ids if x not in ids]
            ids, total = extra + ids, total + len(extra)
        docs = []
        if ids:
            summ = get("esummary.fcgi", db="pubmed", id=",".join(ids))["result"]
            for pid in ids:
                s = summ.get(pid, {})
                if not s.get("title") or s["title"].lower().startswith(SKIP_TITLES):
                    continue
                doc = {"p": pid, "t": s["title"].rstrip("."), "j": s.get("source", ""),
                       "y": (s.get("pubdate") or "")[:4]}
                if prev and ((pid in prev_new) if same_day else (pid not in seen)):
                    doc["n"] = 1
                docs.append(doc)
        out.append({"title": t["title"], "issue": t["issue"], "q": t["cq"],
                    "tw": "" if t["tw"] in dead else "https://tox.tw/" + t["tw"],
                    "total": total, "docs": docs})
        print(f"[{i}/{len(TOPICS)}] {t['title'][:20]}  共識文件 {total} 篇")

    data = {"generated": today, "years": YEARS, "consensus_filter": CONSENSUS,
            "new_since": (prev.get("new_since") if same_day else prev.get("generated")) or "",
            "topics": out}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"完成：{len(out)} 個主題 → {OUT}")


if __name__ == "__main__":
    main()
