# -*- coding: utf-8 -*-
"""qa_p6_interaction —— P6 骨架×配方 2×2 的交互检验（`plans/253`）。0 次模型调用。

四格（场景 1、n=70）：
  state × 基线   = seam2_1 前 70 份
  chain × 基线   = sk_chain_base（已有 70）
  state × +nofig = a_p6_state_nofig
  chain × +nofig = a_p6_chain_nofig
漂移控制：chain × 基线 **重跑** = a_p6_chain_base_rep（估计"同配方跨批漂移"）

交互 = (state_nofig − state_base) − (chain_nofig − chain_base)
按 `plans/253` §四：只有 `C` 轴的交互可判（MDE≈1.18，n=70）。
"""
from __future__ import annotations

import json
import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_metrics as Q   # noqa: E402
import defect_axes as D  # noqa: E402

SEED, BOOT = 20261205, 2000
CELLS = {
    "state_base": ("seam2_1", 70),
    "chain_base": ("sk_chain_base", None),
    "state_nofig": ("a_p6_state_nofig", None),
    "chain_nofig": ("a_p6_chain_nofig", None),
    "chain_base_rep": ("a_p6_chain_base_rep", None),
}
CELLS_DRIFT = {k: v for k, v in CELLS.items() if k != "chain_base_rep"}


def load_cell(tag: str, sub: int | None) -> list[dict]:
    rows = Q.load(tag)
    return rows[:sub] if sub else rows


def boot_diff(xs, ys, reps=BOOT):
    rng = random.Random(SEED)
    nx, ny = len(xs), len(ys)
    ds = sorted(st.median([xs[rng.randrange(nx)] for _ in range(nx)])
                - st.median([ys[rng.randrange(ny)] for _ in range(ny)]) for _ in range(reps))
    return ds[int(0.025 * reps)], ds[int(0.975 * reps) - 1]


def main() -> int:
    data = {}
    table = {}
    for k, (tag, sub) in CELLS.items():
        r = load_cell(tag, sub)
        if not r:
            print("!! %s 无稿" % tag)
            return 1
        data[k] = r
        c = Q.col(r, "C")
        table[k] = {"tag": tag, "n": len(r), "C_med": st.median(c), "C_mean": st.mean(c)}
        print("%-15s tag=%-20s n=%3d  C 中位 %5.2f  C 均值 %5.2f"
              % (k, tag, len(r), st.median(c), st.mean(c)))

    print("\n-- 主效应（C 轴）--")
    eff = {}
    for skel in ("state", "chain"):
        a = Q.col(data[skel + "_nofig"], "C")
        b = Q.col(data[skel + "_base"], "C")
        d = st.median(a) - st.median(b)
        lo, hi = boot_diff(a, b)
        eff[skel] = d
        print("  %-5s nofig − base = %+6.2f  CI[%+6.2f,%+6.2f]" % (skel, d, lo, hi))

    print("\n-- 交互（C 轴，预注册 MDE ≈ 1.18）--")
    inter = eff["state"] - eff["chain"]
    # 交互的 bootstrap：四格各自重抽
    rng = random.Random(SEED)
    ds = []
    for _ in range(BOOT):
        med = {}
        for k in CELLS_DRIFT:
            xs = Q.col(data[k], "C")
            n = len(xs)
            med[k] = st.median([xs[rng.randrange(n)] for _ in range(n)])
        ds.append((med["state_nofig"] - med["state_base"]) - (med["chain_nofig"] - med["chain_base"]))
    ds.sort()
    lo, hi = ds[int(0.025 * BOOT)], ds[int(0.975 * BOOT) - 1]
    print("  交互 = %+6.2f  CI[%+6.2f,%+6.2f]  ⇒ %s"
          % (inter, lo, hi, "|CI| 排除 0" if (lo > 0 or hi < 0) else "CI 含 0"))

    print("\n-- 漂移控制（chain × 基线：旧批 vs 重跑）--")
    a = Q.col(data["chain_base"], "C")
    b = Q.col(data["chain_base_rep"], "C")
    d = st.median(b) - st.median(a)
    lo2, hi2 = boot_diff(b, a)
    print("  chain_base_rep − sk_chain_base = %+6.2f  CI[%+6.2f,%+6.2f]  （若 |漂移| ≥ 交互 MDE 1.18 ⇒ 结论降级）"
          % (d, lo2, hi2))

    print("\n-- 判据 --")
    print("  M2（|交互| ≥ 1.18）：%s" % ("成立" if abs(inter) >= 1.18 else "**不成立**"))
    drift_ok = abs(d) < 1.18
    print("  漂移 < 1.18：%s ⇒ %s" % ("是" if drift_ok else "否",
                                 "交互结论可用" if drift_ok else "**整批降级为未能证明**"))

    out = ROOT / "results" / "qa_p6_interaction.json"
    out.write_text(json.dumps({"cells": table, "effects": eff, "interaction": inter,
                               "interaction_ci": [lo, hi], "drift": d, "drift_ci": [lo2, hi2],
                               "seed": SEED, "boot": BOOT}, ensure_ascii=False, indent=1),
                   encoding="utf-8", newline="")
    print("\n→ results/qa_p6_interaction.json")
    return 0


def _c_hits(tag: str, sub: int | None, _i: int) -> list[int]:
    return []


if __name__ == "__main__":
    raise SystemExit(main())
