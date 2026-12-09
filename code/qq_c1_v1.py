# -*- coding: utf-8 -*-
"""C1 的 **V1 先行门控**（纯本地，零调用）：插回触发词的代价有多大。

与 `code/qq_p480b_v1.py`（P167）**同一把尺子**（`results/mainarm_axes.json` 的 `sd_lean6`）、
同一组门限，只把方向反过来：

  · 目标轴 C：treat 的 C **高于** ctrl，且 |Δ| ≥ 0.5 SD
  · 其余六轴（O3c/O3/S1/C2/Bc/ci）：每轴 |Δ| ≤ **0.10 SD**（这是「其余六轴按住」的机判形式）
  · 篇幅：中位 |Δ| ≤ 15 字（本器械实测 ≤2 字）
  · ΔC 落在 0.98±25%（[0.74, 1.23]／千字）；不在记**偏离**，不放宽门限

⚠️ 门过 ≠ 臂干净：六轴是**本文的七轴仪器**，仪器看不见的差别它不会报。所以即便六轴全绿，
本文仍只能说「在七轴仪器与篇幅这两个口径上按住」，不能说「只动了 C」（§6 第 2、3 条的措辞约束）。

用法：python -X utf8 code/qq_c1_v1.py
输出：results/qq_c1_v1.json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from batch_stats import feat  # noqa: E402

AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
TXT = ROOT / "results" / "qq_c1_texts.json"
SDJ = ROOT / "results" / "mainarm_axes.json"
OUT = ROOT / "results" / "qq_c1_v1.json"

TARGET = (0.74, 1.23)     # ΔC 预注册带（0.98 ± 25%）
AX_BAND = 0.10            # 其余六轴 |Δ/SD| 上限
LEN_MED = 15              # 篇幅中位 |Δ| 上限


def main() -> int:
    tx = json.loads(TXT.read_text(encoding="utf-8"))["texts"]
    sd = json.loads(SDJ.read_text(encoding="utf-8"))["sd_lean6"]
    rows, dC, dlen = {}, [], []
    for key, e in sorted(tx.items()):
        a, b = feat(e["treat"]), feat(e["ctrl"])
        d = {ax: a[ax] - b[ax] for ax in AX}
        rows[key] = {"d": {k: round(v, 4) for k, v in d.items()},
                     "d_sd": {k: round(d[k] / sd[k], 3) for k in AX},
                     "len_treat": e["meta"]["len_treat"], "len_ctrl": e["meta"]["len_ctrl"]}
        dC.append(d["C"])   # feat() 的 C 已是每千字率，不再换算
        dlen.append(e["meta"]["len_treat"] - e["meta"]["len_ctrl"])
    med_sd = {ax: st.median(v["d_sd"][ax] for v in rows.values()) for ax in AX}
    others = {ax: abs(med_sd[ax]) for ax in AX if ax != "C"}
    verdict = {
        "n_texts": len(rows),
        "dC_median_per_k": round(st.median(dC), 4),
        "dC_band": [TARGET[0], TARGET[1]],
        "dC_in_band": TARGET[0] <= st.median(dC) <= TARGET[1],
        "C_sd_median": round(med_sd["C"], 3),
        "C_gate": abs(med_sd["C"]) >= 0.5 and med_sd["C"] > 0,
        "six_axis_sd_median": {k: round(v, 3) for k, v in others.items()},
        "six_axis_gate": all(v <= AX_BAND for v in others.values()),
        "len_median_abs": st.median(abs(x) for x in dlen),
        "len_gate": st.median(abs(x) for x in dlen) <= LEN_MED,
    }
    verdict["V1_pass"] = bool(verdict["C_gate"] and verdict["six_axis_gate"]
                              and verdict["len_gate"] and verdict["dC_in_band"])
    OUT.write_text(json.dumps({"verdict": verdict, "texts": rows}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("C1 V1 门控（%d 篇）：" % verdict["n_texts"])
    print("  C：中位 Δ/SD %+.3f ⇒ %s" % (med_sd["C"], "过" if verdict["C_gate"] else "未过"))
    print("  其余六轴中位 |Δ/SD|：%s ⇒ %s"
          % ("、".join("%s %+.3f" % (k, v) for k, v in sorted(others.items())),
             "过" if verdict["six_axis_gate"] else "未过"))
    print("  ΔC 中位 %+.4f/千字（带 [%.2f,%.2f]）⇒ %s"
          % (verdict["dC_median_per_k"], TARGET[0], TARGET[1],
             "在带内" if verdict["dC_in_band"] else "出带（记偏离）"))
    print("  篇幅中位 |Δ| %d 字 ⇒ %s" % (verdict["len_median_abs"],
                                        "过" if verdict["len_gate"] else "未过"))
    print("  ⇒ V1 %s" % ("**全过**" if verdict["V1_pass"] else "**未过**（按纪律只能作探索性，或先修器械）"))
    return 0 if verdict["V1_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
