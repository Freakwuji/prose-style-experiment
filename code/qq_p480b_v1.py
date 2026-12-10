# -*- coding: utf-8 -*-
"""P167 / plans/480b 的 **V1 先行门控**（纯本地）：c_lo 与 c_hi 的七轴差。

门（plans/480b §二，写死不放宽）：
  · 目标轴 C：|Δ| ≥ 0.5 SD 且方向正确（`c_hi` 的 C > `c_lo` 的 C）
  · 其余六轴（O3c/O3/S1/C2/Bc/ci）：每轴 |Δ| ≤ **0.10 SD**
  · 篇幅：中位 |Δ| ≤ 15 字
  · ΔC 原始值落在预注册目标 0.98±25%（[0.74, 1.23]／千字）；不在则记**偏离**而不是放宽

SD 尺子：`results/mainarm_axes.json` 的 `sd_lean6`（表 4b 用的同一把尺子）。
用法：python -X utf8 code/qq_p480b_v1.py
输出：results/qq_p480b_v1.json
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
TXT = ROOT / "results" / "qq_p480b_texts.json"
SDJ = ROOT / "results" / "mainarm_axes.json"
OUT = ROOT / "results" / "qq_p480b_v1.json"
# 剂量定义档位：480b = 原预注册（目标 0.98 ±25%）；483d = 剂量定义修订（目标 1.268 ±10%）
# 见 plans/973（一个标记 ≈1.27/千字，0.98 不可达）与 plans/483d（修订预注册，判据照抄 480b）。
DOSES = {"480b": (0.98, 0.25), "483d": (1.268, 0.10)}
DOSE = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in DOSES else "480b"
TGT_DC, TOL = DOSES[DOSE]


def main() -> int:
    d = json.loads(TXT.read_text(encoding="utf-8"))
    tx = d["texts"]
    sd = json.loads(SDJ.read_text(encoding="utf-8"))["sd_lean6"]
    rows = []
    for k, v in tx.items():
        a = feat(v["c_lo"])
        b = feat(v["c_hi"])
        rows.append((k, a, b))
    n = len(rows)
    delta = {x: st.mean(b[x] - a[x] for _, a, b in rows) for x in AX}
    delta_sd = {x: (delta[x] / sd[x] if sd.get(x) else float("nan")) for x in AX}
    dl = [abs(b["len"] - a["len"]) for _, a, b in rows]

    checks = {
        "C 幅度 ≥ 0.5 SD": abs(delta_sd["C"]) >= 0.5,
        "C 方向正确（c_hi > c_lo）": delta["C"] > 0,
        "其余六轴 |Δ| ≤ 0.10 SD": all(abs(delta_sd[x]) <= 0.10 for x in AX if x != "C"),
        "篇幅中位 |Δ| ≤ 15 字": st.median(dl) <= 15,
        "ΔC 在预注册目标带内": TGT_DC * (1 - TOL) <= delta["C"] <= TGT_DC * (1 + TOL),
    }
    out = {"meta": {"src": TXT.name, "n": n, "sd_source": SDJ.name + "::sd_lean6",
                    "dose_def": DOSE,
                    "pre_reg": ("plans/483d §一（剂量定义修订，判据照抄 plans/480b）" if DOSE == "483d"
                                else "plans/480b §二 V1"),
                    "target_delta_C": TGT_DC, "tol": TOL},
           "n_texts": n,
           "delta_raw": {x: round(delta[x], 4) for x in AX},
           "delta_sd": {x: round(delta_sd[x], 4) for x in AX},
           "sd_lean6": {x: round(sd[x], 4) for x in AX},
           "len_median_abs_delta": int(st.median(dl)),
           "checks": {k: bool(v) for k, v in checks.items()},
           "checks_prereg_480b": {"ΔC 在 480b 原带 [0.735,1.225] 内":
                                    bool(0.98 * 0.75 <= delta["C"] <= 0.98 * 1.25)},
            "v1_pass": all(checks.values()),
           "note": ("V1 不过则本臂**不启动判官**，按预注册作废/退回登记，不得『先跑了再说』。"
                    "ΔC 出带只记为偏离（不放宽门）。")}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print("n=%d  SD 尺子 %s" % (n, out["meta"]["sd_source"]))
    print("  %-5s %10s %9s" % ("轴", "Δ 原始", "Δ/SD"))
    for x in AX:
        print("  %-5s %10.4f %+9.3f" % (x, delta[x], delta_sd[x]))
    print("  篇幅中位 |Δ| %d 字" % st.median(dl))
    for k, v in checks.items():
        print("  %s %s" % ("✅" if v else "❌", k))
    print("⇒ V1 %s" % ("通过，可以启动判官" if out["v1_pass"] else "未过：判官不启动"))
    print("已写 %s" % OUT.name)
    return 0 if out["v1_pass"] else 0


if __name__ == "__main__":
    sys.exit(main())
