# -*- coding: utf-8 -*-
"""`plans/446`：s1 原题 vs 新题（零额外调用）——咬合水平是场景性质还是题面性质？"""
from __future__ import annotations

import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS      # noqa: E402
import qa_compare as Q         # noqa: E402

EDGE = 39.13
ARMS = [("原题 a_p12_v1", "a_p12_v1"), ("新题 a_q2_s1_c", "a_q2_s1_c")]


def stat(tag, scene=1):
    d = ROOT / "results" / "pool_n19" / tag
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % scene))]
    n = len(rows)
    o3 = [r["O3c"] for r in rows]
    out = {"n": n, "O3c_mean": st.mean(o3), "O3c_med": st.median(o3),
           "O3c_sd": st.pstdev(o3),
           "below": sum(1 for v in o3 if v < EDGE) / n,
           "med_len": st.median([r["len"] for r in rows]),
           "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
           "clean": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0) / n,
           "strict": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0
                         and EDGE <= r["O3c"] <= 78.26) / n}
    out["O3c_se"] = out["O3c_sd"] / math.sqrt(n)
    out["strict_ci"] = Q.wilson(round(out["strict"] * n), n)
    return out


def main() -> int:
    res = {name: stat(tag) for name, tag in ARMS}
    print("%-18s %5s %9s %9s %9s %10s %8s %8s %8s" %
          ("臂", "n", "O3c均值", "O3c中位", "O3c SD", "低于下沿", "长度门", "干净稿", "严格率"))
    for name, _ in ARMS:
        r = res[name]
        print("%-18s %5d %9.2f %9.2f %9.2f %9.1f%% %7.1f%% %7.1f%% %7.1f%%" %
              (name, r["n"], r["O3c_mean"], r["O3c_med"], r["O3c_sd"],
               100 * r["below"], 100 * r["gate"], 100 * r["clean"], 100 * r["strict"]))

    a, b = res["原题 a_p12_v1"], res["新题 a_q2_s1_c"]
    d_med = b["O3c_med"] - a["O3c_med"]
    d_mean = b["O3c_mean"] - a["O3c_mean"]
    mde_o3 = 2.8 * math.sqrt(a["O3c_se"] ** 2 + b["O3c_se"] ** 2)
    d_strict = b["strict"] - a["strict"]
    mde_strict = 2.8 * math.sqrt(a["strict"] * (1 - a["strict"]) / a["n"]
                                 + b["strict"] * (1 - b["strict"]) / b["n"])
    d_below = b["below"] - a["below"]
    mde_below = 2.8 * math.sqrt(a["below"] * (1 - a["below"]) / a["n"]
                                + b["below"] * (1 - b["below"]) / b["n"])

    print("\nO3c 中位差 %+.2f（MDE %.2f，z %.2f）；均值差 %+.2f（MDE %.2f）"
          % (d_med, mde_o3, abs(d_med) / mde_o3, d_mean, mde_o3))
    print("低于下沿：%.1f%% → %.1f%%（Δ %+.1fpp，MDE %.1fpp）"
          % (100 * a["below"], 100 * b["below"], 100 * d_below, 100 * mde_below))
    print("严格率：%.1f%% → %.1f%%（Δ %+.1fpp，MDE %.1fpp，z %.2f）"
          % (100 * a["strict"], 100 * b["strict"], 100 * d_strict, 100 * mde_strict,
             abs(d_strict) / mde_strict if mde_strict else 0))

    print("\n—— 判据 ——")
    j1 = d_med >= 5.74
    both_low = all(r["below"] >= 0.63 for r in (a, b))
    print("J1（O3c 中位差 ≥ 5.74）：%+.2f ⇒ %s" % (d_med, "成立" if j1 else "**未成立**"))
    print("J2（差 < 5.74 且两题都 ≥63%% 低于下沿）：差 %+.2f、低于下沿 %.0f%%/%.0f%% ⇒ %s"
          % (d_med, 100 * a["below"], 100 * b["below"],
             "成立" if (not j1 and both_low) else "**未成立**"))
    d_gate = b["gate"] - a["gate"]
    mde_gate = 2.8 * math.sqrt(a["gate"] * (1 - a["gate"]) / a["n"]
                               + b["gate"] * (1 - b["gate"]) / b["n"])
    print("长度门：%.1f%% → %.1f%%（Δ %+.1fpp，MDE %.1fpp，z %.2f）"
          % (100 * a["gate"], 100 * b["gate"], 100 * d_gate, 100 * mde_gate,
             abs(d_gate) / mde_gate if mde_gate else 0))
    print("J3（新题严格率 >= 13%%）：%.1f%% ⇒ %s"
          % (100 * b["strict"], "成立" if b["strict"] >= 0.13 else "**未能证明**"))
    print("参考 J4（题面对咬合与长度的方向是否相反）：O3c %+.2f 而长度门 %+.1fpp ⇒ %s"
          % (d_med, 100 * d_gate,
             "**反向**" if (d_med > 0 > d_gate) or (d_med < 0 < d_gate) else "同向"))

    (ROOT / "results" / "qa_q2_s1_eval.json").write_text(
        json.dumps({"arms": res, "d_med": d_med, "mde_o3": mde_o3,
                    "d_strict": d_strict, "mde_strict": mde_strict,
                    "d_below": d_below, "mde_below": mde_below},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_q2_s1_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
