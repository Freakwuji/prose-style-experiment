# -*- coding: utf-8 -*-
"""R316 结论登记册：本系列**能回答**与**不能回答**什么，以及引用规则。

每条结论都绑定 evidence（文件 + 必须能在该文件里找到的数字串），
`--check` 会逐条验证；数字对不上就 FAIL。这样结论与数据永不失联。

用法：
  python -X utf8 code/claims.py --check   # 校验所有 evidence
  python -X utf8 code/claims.py --render  # 生成 plans/175 的表格部分
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = ROOT / "results"

# (编号, 结论, [(结果文件, 必须出现的数字串...)], 允许的用法, 禁止的用法)
CLAIMS = [
    ("C1", "配对判官是**原文检测器**，不是文风判官",
     [("judge_form.json", ["0", "18"]), ("judge_combo.json", ["0", "36"]),
      ("judge_form.json", ["dose"])],
     "测「这段是不是未改动的原文」", "把它当「像不像人」的证据"),
    ("C2", "绝对评分测的是**短句密度**，与「像人」方向相反",
     [("judge_abs.json", ["5.25", "7.08", "0.972", "4.83", "6.11", "0.833"]),
      ("judge_vs_metrics.json", ["-0.614", "-0.694"])],
     "测「人类偏好」，且同时报 sent_mean 与 four_gram", "单独引用分数差当文风结论"),
    ("C3", "换人格提示词不改变判定（模型级行为）",
     [("judge_persona.json", ["all_same", "12"])],
     "说明为什么调提示词无效", "据此断言「判官公正」"),
    ("C4", "机器稿**句子短**：19.08 字 vs 人类 37.22 字",
     [("style_fingerprint.json", ["19.08", "37.2168", "0.062"])],
     "句中位数/均值对比", "把均值当分布（需同时报 AUC .062）"),
    ("C5", "机器稿**标点多**：0.170 vs 0.126",
     [("style_fingerprint.json", ["0.1703", "0.126", "0.889"])],
     "标点密度对比", "声称可无损降低（见 C9）"),
    ("C6", "机器稿**段落长**：84.19 vs 54.50",
     [("style_fingerprint.json", ["84.191", "54.499", "0.854"])],
     "段落长度对比", "声称只能靠删字（内容层改写可修，见 C8）"),
    ("C7", "机器稿**复读低**：0.0021 vs 0.0135",
     [("style_fingerprint.json", ["0.0021", "0.0135", "0.094"])],
     "4-gram 复读对比", "声称能靠局部复制修好（见 C10）"),
    ("C8", "**结构可对齐**：v4 到人类质心 1.94，人类自距 1.85；段长 54.78、句长 30.69",
     [("pipeline_v4.json", ["1.937", "1.846", "54.779", "30.689", "0.223"])],
     "说明段/句/主语可伪造", "声称「已通过人味检测」——判官协议本身不成立（C1/C2）"),
    ("C9", "**标点密度不可伪造**：所有不伤语法的办法都用过，密度不动",
     [("pipeline_v4.json", ["0.165"]), ("humanize.json", ["0.134"]),
      ("style_fingerprint.json", ["0.126"])],
     "把标点密度列为硬边界", "用 v2 的 0.134 当成绩——它产病句"),
    ("C10", "**词句复读不可伪造**：三次独立尝试最多到 0.012（人类 0.0135）",
     [("humanize_v3.json", ["0.002"]), ("style_fingerprint.json", ["0.0135"])],
     "把复读列为硬边界", "声称局部注入可行——读如口吃"),
    ("C11", "内容层改写**保真**：数字/人名 1.000，高频 4-gram 保留 .717，相似度 .956",
     [("content_eval.json", ["1.0", "0.717", "0.956", "0.99"])],
     "说明改写未篡改事实", "声称改写「等于没改」——相似度 .956≠1.0"),
    ("C12", "判官协议选择**必须先跑自检**（三条闸门）",
     [("judge_form.json", ["form_total"])],
     "任何新实验开始前", "跳过自检直接开跑"),
]

RULES = [
    ("R1", "任何**单模式**命中率都不得单独当作文风判断引用", "C1/C2"),
    ("R2", "引用 z 值（质心距离）必须说明是**每本留一**（leave-one-out）口径", "C8"),
    ("R3", "引用 v2 的漂亮指标时必须同时说明它**产病句**", "C9"),
    ("R4", "mid（临界）档位只作诊断，不进结论", "全部"),
    ("R5", "活动 key 有有效期，判官结果只引用**汇总**，不承诺逐字复现", "C2"),
]


def check() -> int:
    print("== R316 结论登记册校验")
    bad = []
    for cid, claim, ev, _use, _forbid in CLAIMS:
        for fname, tokens in ev:
            p = R / fname
            if not p.exists():
                print("   %-4s %-28s **缺文件**" % (cid, fname))
                bad.append((cid, fname, "missing"))
                continue
            txt = p.read_text(encoding="utf-8")
            miss = [t for t in tokens if t not in txt]
            status = "PASS" if not miss else "**FAIL** 缺 %s" % miss
            print("   %-4s %-22s %-22s %s" % (cid, fname, ",".join(tokens), status))
            if miss:
                bad.append((cid, fname, miss))
    print("\n   %d 条结论 / %d 条引用规则；校验项 %d，失败 %d"
          % (len(CLAIMS), len(RULES), sum(len(e) for _, _, e, _, _ in CLAIMS), len(bad)))
    return 0 if not bad else 1


def render() -> str:
    L = ["## 1. 能回答（每条都有数据锚）\n",
         "| 编号 | 结论 | 证据文件 | 允许的用法 | 禁止的用法 |",
         "|---|---|---|---|---|"]
    for cid, claim, ev, use, forbid in CLAIMS:
        files = "、".join("`results/%s`" % f for f, _ in ev)
        L.append("| %s | %s | %s | %s | %s |" % (cid, claim, files, use, forbid))
    L += ["", "## 2. 引用规则（违反即不得引用）\n",
          "| 编号 | 规则 | 关联结论 |", "|---|---|---|"]
    for rid, rule, ref in RULES:
        L.append("| %s | %s | %s |" % (rid, rule, ref))
    L += ["", "## 3. 不能回答（本系列的边界）\n",
          "| 问题 | 为什么不能 |", "|---|---|",
          "| 哪段文字像不像人？ | 三种判官协议都测不到：pair 测原文、abs 测密度、人格提示词无效 |",
          "| 能不能骗过 AI 检测器？ | 未做；配对模式 36/36 反向指认原文，任何「改一改骗过」的路线都不成立 |",
          "| 复制标点密度能否无损？ | 不能：删逗号=病句（v2）、加标点=更密、改写=不动 |",
          "| 复制作者用词惯性能否局部实现？ | 不能：三次独立尝试最多 0.012（人类 0.0135） |",
          "| 这些结论能否外推到其他语料？ | 不能：全部基于 12 人写 + 12 机器，且 z 是每本留一 |",
          ""]
    return "\n".join(L)


def main() -> int:
    if "--check" in sys.argv:
        return check()
    if "--render" in sys.argv:
        p = ROOT / "plans" / "175-能回答与不能回答-2026-12-04.md"
        head = ("# 本系列能回答什么 / 不能回答什么（R316–R320）\n\n"
                "> 2026-12-04 09:35–09:55，s31。表格由 `code/claims.py --render` 生成；\n"
                "> `code/claims.py --check` 逐条回读证据文件，数字对不上即 FAIL。\n\n")
        p.write_text(head + render(), encoding="utf-8", newline="")
        print("→ %s" % p)
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
