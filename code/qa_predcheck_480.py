# -*- coding: utf-8 -*-
"""`plans/480`：定量预测检验——按 479 拟合的直线预测新题面的 ΔC3 与残值。"""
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

EDGE_LO, EDGE_HI = 39.13, 78.26
SC = 3
SLOPE, INTERCEPT = -0.5618, 22.44       # 479 的最小二乘（写死在预注册里）
A_BASE, A_CG = "a_q5_s3_c12_q5", "a_q5_s3_cg12_q5"


def stat(tag):
    d = ROOT / "results" / "pool_n19" / tag
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % SC))]
    n = len(rows)
    lens = [r["len"] for r in rows]
    clean = [r for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0]
    strict = [r for r in clean if EDGE_LO <= r["O3c"] <= EDGE_HI]
    return {"n": n, "med_len": st.median(lens), "sd_len": st.pstdev(lens),
            "short": sum(1 for r in rows if r["len"] < 600) / n,
            "long": sum(1 for r in rows if r["len"] > 900) / n,
            "c3_flag": sum(1 for r in rows if r["C3"] != 0) / n,
            "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
            "clean": len(clean) / n, "strict": len(strict) / n,
            "O3c_med": st.median([r["O3c"] for r in rows])}


def main() -> int:
    a, b = stat(A_BASE), stat(A_CG)
    print("%-12s %4s %7s %7s %8s %8s %8s %8s %8s" %
          ("臂", "n", "中位", "偏短", "C3命中", "长度门", "干净稿", "严格率", "O3c中位"))
    for name, r in (("state@1200", a), ("conn1g@1200", b)):
        print("%-12s %4d %7.1f %6.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%% %8.2f" %
              (name, r["n"], r["med_len"], 100 * r["short"], 100 * r["c3_flag"],
               100 * r["gate"], 100 * r["clean"], 100 * r["strict"], r["O3c_med"]))

    base = a["c3_flag"]
    meas = b["c3_flag"] - base
    pred = INTERCEPT / 100 + SLOPE * base
    mde = 2.8 * math.sqrt(a["c3_flag"] * (1 - a["c3_flag"]) / a["n"]
                          + b["c3_flag"] * (1 - b["c3_flag"]) / b["n"])
    print("\n—— 定量预测对照（直线：Δ = 22.44 − 0.5618·基线）——")
    print("实测基线 C3      = %.1f%%" % (100 * base))
    print("预测 ΔC3         = %+.1fpp" % (100 * pred))
    print("实测 ΔC3         = %+.1fpp（MDE %.1fpp，z %+.2f）" % (100 * meas, 100 * mde, meas / mde if mde else 0))
    err = meas - pred
    print("预测误差         = %+.1fpp" % (100 * err))
    pred_res = 0.438 * base + 0.2244
    print("预测残值         = %.1f%%" % (100 * pred_res))
    print("实测残值         = %.1f%%（误差 %+.1fpp）" % (100 * b["c3_flag"], 100 * (b["c3_flag"] - pred_res)))

    print("\n—— 判据 ——")
    print("J0（基线 C3 ≥ 55%%）：%.1f%% ⇒ %s" % (100 * base, "成立" if base >= 0.55 else "**未成立（题面没造出来）**"))
    print("J1（Δ < 0）：%+.1fpp ⇒ %s" % (100 * meas, "成立" if meas < 0 else "**未成立**"))
    ok2 = abs(err) <= 0.08
    print("J2（|误差| ≤ 8pp）：%+.1fpp ⇒ %s" % (100 * err, "成立" if ok2 else "**未能证明**"))
    ok3 = abs(b["c3_flag"] - pred_res) <= 0.08
    print("J3（残值在预测 ±8pp）：%+.1fpp ⇒ %s"
          % (100 * (b["c3_flag"] - pred_res), "成立" if ok3 else "**未能证明**"))
    ok4 = all(600 <= r["med_len"] <= 900 for r in (a, b))
    print("J4（两臂中位 600–900）：%.1f / %.1f ⇒ %s"
          % (a["med_len"], b["med_len"], "成立" if ok4 else "**未成立**"))
    print("J5（conn1g 严格率 ≥ 基线）：%.1f%% vs %.1f%% ⇒ %s"
          % (100 * b["strict"], 100 * a["strict"],
             "成立" if b["strict"] >= a["strict"] else "**未成立**"))

    (ROOT / "results" / "qa_predcheck_480.json").write_text(
        json.dumps({"state": a, "conn1g": b, "base_c3": base, "pred_delta": pred,
                    "meas_delta": meas, "err": err, "pred_resid": pred_res}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print("\n→ results/qa_predcheck_480.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
