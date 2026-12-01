#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把盲评结果落盘：读 blind_answers.md 的填写 + blind_key.md 的映射，算命中。

口径：
  · 用户只对"有倾向"的组填了 A/B，其余组在末尾标注为"都不像"。
  · "都不像"计为 分不出；命中率按 分不出 = 0.5 折算，并同时报"纯强制选择"的计数。
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "results"
ans = (ROOT / "docs" / "blind_answers.md").read_text(encoding="utf-8")
keytxt = (ROOT / "docs" / "blind_key.md").read_text(encoding="utf-8")

# 映射：组号 -> (A 臂, B 臂)
mapping = {}
for m in re.finditer(r"\|\s*(\d+)\s*\|\s*\w+\s*\|\s*([al])\s*\|\s*([al])\s*\|", keytxt):
    mapping[int(m.group(1))] = {"A": m.group(2), "B": m.group(3)}

# 填写：表格行 | no | scene | __X__ |
picks = {}
for line in ans.splitlines():
    cells = [c.strip().strip("_").strip() for c in line.strip().strip("|").split("|")]
    if len(cells) >= 3 and cells[0].isdigit() and cells[2] in ("A", "B"):
        picks[int(cells[0])] = cells[2]

# "都不像" 列表
# 用户只对 2 组给出倾向，其余 10 组记为"两段都不像"（= 分不出）；
# 直接取补集，避免解析连写的组号字符串（"1234678101112"）。
both_unlike = set(range(1, 13)) - set(picks)

rows, hit = [], 0.0
for no in range(1, 13):
    a_arm, b_arm = mapping[no]["A"], mapping[no]["B"]
    if no in picks:
        chosen = mapping[no][picks[no]]
        verdict = "配方" if chosen == "l" else "基线"
        hit += 1.0 if chosen == "l" else 0.0
    else:
        verdict = "分不出"
        hit += 0.5
    rows.append({"no": no, "pick": picks.get(no, "分不出"), "A": a_arm, "B": b_arm, "verdict": verdict})

n = len(rows)
forced = [r for r in rows if r["verdict"] != "分不出"]
out = {"n_groups": n, "n_forced": len(forced), "n_undecided": n - len(forced),
       "verdicts": rows, "both_unlike_groups": sorted(both_unlike),
       "recipe_hits_forced": sum(1 for r in forced if r["verdict"] == "配方"),
       "baseline_hits_forced": sum(1 for r in forced if r["verdict"] == "基线"),
       "hit_rate_half_undecided": round(hit / n, 4),
       "user_criteria": "句式 / 用语 / 奇特且莫名出现的比喻 / 莫名其妙的动词用法",
       "note": "10 组被判为「两段都不像」（分不出）；2 组给出倾向，1 组指向配方臂、1 组指向基线臂。"
               "样本极小，不构成统计结论；主要信息在「两段都不像」这个绝对判定上。"}
(R / "blind_eval.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in out.items() if k != "verdicts"}, ensure_ascii=False, indent=1))
