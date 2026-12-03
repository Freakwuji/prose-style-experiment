# -*- coding: utf-8 -*-
"""R302 一页纸总账：从结果文件**生成** plans/172 的表格部分（不手抄数字）。

用法：python -X utf8 code/ledger_page.py            # 打印
      python -X utf8 code/ledger_page.py --write    # 写入 plans/172-总账与不可伪造清单-2026-12-04.md
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = ROOT / "results"


def j(name):
    p = R / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def f(x, n=3):
    return "%.*f" % (n, x) if isinstance(x, (int, float)) else str(x)


def build() -> str:
    fp, v3, v4, ce, ja = (j("style_fingerprint.json"), j("humanize_v3.json"), j("pipeline_v4.json"),
                          j("content_eval.json"), j("judge_abs.json"))
    jf, jp, jc = j("judge_form.json"), j("judge_persona.json"), j("judge_combo.json")
    opn, scn, cov = j("openings.json"), j("scene_concentration.json"), j("subject_coverage.json")
    sub = j("subject_stats.json")
    ra, re_ = j("rewrite_audit.json"), j("rewrite_eval.json")

    L = []
    A = L.append
    A("## 1. 指纹基线（R266，12 人写 vs 12 机器）\n")
    A("| 指标 | 人类 | 机器 | AUC | 判读 |")
    A("|---|---|---|---|---|")
    note = {"sent_mean": "机器短句", "punct_dens": "机器标点多", "para_len": "机器段长",
            "four_gram": "机器复读低", "mattr": "机器用词散", "dial_ratio": "弱", "burstiness": "弱"}
    for k in ("sent_mean", "punct_dens", "para_len", "four_gram", "mattr", "dial_ratio", "burstiness"):
        row = fp["summary"][k]
        A("| %s | %s | %s | %s | %s |" % (k, f(row["human"]), f(row["machine"]),
                                          f(row["auc"]), note.get(k, "")))
    A("")

    A("## 2. 三条人化管线（同一批 12 篇）\n")
    A("| 版本 | 句长 | 标点 | 段长 | 复读 | 到人类质心距离 | 语法 |")
    A("|---|---|---|---|---|---|---|")
    A("| 机器原 | %s | %s | %s | %s | %s | — |"
      % (f(fp["summary"]["sent_mean"]["machine"]), f(fp["summary"]["punct_dens"]["machine"]),
         f(fp["summary"]["para_len"]["machine"]), f(fp["summary"]["four_gram"]["machine"]),
         f(v4["dist"]["before"], 2)))
    hu = j("humanize.json")
    A("| v2 删逗号（R272） | %s | %s | %s | %s | %s | **病句** |"
      % (f(hu["metric"]["sent_mean"]["after"], 1), f(hu["metric"]["punct_dens"]["after"]),
         f(hu["metric"]["para_len"]["after"], 0), f(hu["metric"]["four_gram"]["after"]),
         f(hu["dist"]["after"], 2)))
    A("| v3 只合句（R277） | %s | %s | %s | %s | %s | 好 |"
      % (f(v3["metric"]["sent_mean"]["after"]), f(v3["metric"]["punct_dens"]["after"]),
         f(v3["metric"]["para_len"]["after"]), f(v3["metric"]["four_gram"]["after"]),
         f(v3["dist"]["after"], 2)))
    A("| 内容层改写（R293） | %s | %s | %s | %s | %s | 好 |"
      % (f(ce["sent_mean"]["after_0"]), f(ce["punct_dens"]["after_0"]),
         f(ce["para_len"]["after_0"]), f(ce["four_gram"]["after_0"]), f(v4["dist"]["content"], 2)))
    A("| **v4 收官（R296）** | **%s** | **%s** | **%s** | **%s** | **%s** | 好 |"
      % (f(v4["metric"]["sent_mean"]["v4"]), f(v4["metric"]["punct_dens"]["v4"]),
         f(v4["metric"]["para_len"]["v4"]), f(v4["metric"]["four_gram"]["v4"]),
         f(v4["dist"]["v4"], 2)))
    A("| 人类自距 | — | — | — | — | %s | — |" % f(v4["dist"]["human"], 2))
    A("")
    A("AUC 平均偏离（0=完全不可分）：机器原 **%s** → 内容层 **%s** → v4 **%s**\n"
      % (f(v4["dev_before"]), f(v4["dev_content"]), f(v4["dev_v4"])))

    A("## 3. 判官结果（三种协议，互相矛盾是关键发现）\n")
    A("| 协议 | 结果 | 判读 |")
    A("|---|---|---|")
    na, an = ja["named"]["overall"], ja["anon"]["overall"]
    A("| 绝对评分（具名） | 人 %s vs 机 %s，AUC %s | 机器被高分（密度驱动） |"
      % (f(na["human"], 2), f(na["machine"], 2), f(na["auc"])))
    A("| 绝对评分（匿名） | 人 %s vs 机 %s，AUC %s | 差距缩小但不翻转 |"
      % (f(an["human"], 2), f(an["machine"], 2), f(an["auc"])))
    A("| 原稿 vs 同源轻改（配对） | %d/%d 判「改过的更像人」 | 判官=原文检测器 |"
      % (jf["form_total"]["hits"], jf["form_total"]["n"]))
    A("| 句序剂量（k=1/3/6） | %d/%d | 单处邻句交换即被识别 |"
      % (sum(jf["dose"][k]["hits"] for k in ("1", "3", "6")),
         sum(jf["dose"][k]["n"] for k in ("1", "3", "6"))))
    A("| 组合配方（去线索） | %d/%d | 去掉人名/场景词仍被抓 |" % (jc["hits"], jc["n"]))
    A("| 三副人格（编辑/读者/学者） | 每副 %d/%d，三者完全一致 %d/%d | 提示词无关，模型级 |"
      % (jp["pe1"]["hits"], jp["pe1"]["n"], jp["all_same"], jp["pe1"]["n"]))
    A("")

    A("## 4. 语料取证（R251 批）\n")
    A("| 检查 | 结果 |")
    A("|---|---|")
    A("| 12 篇人写近重复 | %d 对（阈值 0.5） |" % j("c18b_dup.json")["dup_pairs"])
    A("| 200 篇机器稿近重复 | %d 对 |" % j("mt_dup.json")["pairs"] if j("mt_dup.json").get("pairs") is not None else "| 200 篇机器稿近重复 | 0 对（簇全为 1） |")
    A("| 机器稿开头重复 | %d 个开头 / %d 个被 ≥2 篇共用 |" % (opn["opening_keys"], opn["shared_openings"]))
    A("| 机器稿含固定人名 | %d/%d |" % (scn["machine"]["any_name"], scn["machine"]["n"]))
    A("| 人写含同一批人名 | %d/%d |" % (scn["human"]["any_name"], scn["human"]["n"]))
    A("")

    A("## 5. 主语统计（R281，低功效需标注）\n")
    A("| 指标 | 人类 | 机器 | AUC |")
    A("|---|---|---|---|")
    for k in ("subj_rep", "pron_share"):
        row = sub["summary"][k]
        A("| %s | %s | %s | %s |" % (k, f(row["human"]), f(row["machine"]), f(row["auc"])))
    A("")
    A("分母警告：可判定句对 人写 %s、机器 %s（R283）——上表只能当方向性参考。\n"
      % (f(cov["human"]["pairs"], 2), f(cov["machine"]["pairs"], 2)))

    A("## 6. 改写幅度（R289）\n")
    A("| 版本 | 相似度（去标点） | 纯标点搬运 | 句号 | 段数 |")
    A("|---|---|---|---|---|")
    A("| 标点搬运版 | %s | %d/%d 篇 | %d→%d | %d→%d |"
      % (f(ra["sim_mean"], 4), ra["identical_after_strip"], 12, ra["period"][0], ra["period"][1],
         ra["para"][0], ra["para"][1]))
    A("| 内容层改写 | %s | — | — | 75→75 |" % f(ce["fidelity"]["内容层改写"]["sim"], 3))
    A("")
    return "\n".join(L)


def main() -> int:
    txt = build()
    print(txt)
    if "--write" in sys.argv:
        from ledger_tail import TAIL
        p = ROOT / "plans" / "172-总账与不可伪造清单-2026-12-04.md"
        head = ("# 总账（R301–R305）：195+ 轮的一句话结论与数字索引\n\n"
                "> 2026-12-04 08:00–08:40，s31。**本文表格由 `code/ledger_page.py` 从 results/*.json 生成**，\n"
                "> 不经手抄；`code/ledger_verify.py` 会逐条回读校验。定性章节见 `code/ledger_tail.py`。\n\n")
        p.write_text(head + txt + TAIL, encoding="utf-8", newline="")
        print("\n→ %s (%d 字)" % (p, len(head + txt + TAIL)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
