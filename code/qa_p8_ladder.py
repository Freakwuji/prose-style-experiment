# -*- coding: utf-8 -*-
"""qa_p8_ladder —— P8 上限阶梯分析（`plans/252`）。0 次模型调用。

读数：
  · `C`   = `defect_axes.rates(t)["C"]`（/千字，预注册口径，经 `qa_metrics.feat`）
  · `cnt` = 原始标记计数（像|好像|似的|如同|仿佛|宛如，**合规性用**，不是新指标，只是同一批标记的条数）
推断：
  · 中位 + bootstrap 95% CI（seed 固定，2000 次）
  · 相邻两档的差（ACD）：中位差 + CI
判据见 `plans/252` §五（L2 单调性、L3 N=0 效应、L4 冲突上溢）。
"""
from __future__ import annotations

import json
import random
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_metrics as Q   # noqa: E402
import defect_axes as D  # noqa: E402


SEED, BOOT = 20261205, 2000

ARMS = [
    ("N=0 低冲突", "a_p8_n0_low", "base+nofig", 0, "低"),
    ("N=1 低冲突", "a_p8_n1_low", "base+figquota", 1, "低"),
    ("N=2 低冲突", "a_p8_n2_low", "base+figquota2", 2, "低"),
    ("N=∞ 低冲突", "a_p8_ninf_low", "base", None, "低"),
    ("N=1 高冲突", "a_p8_n1_high", "八元组+figquota", 1, "高"),
    ("N=2 高冲突", "a_p8_n2_high", "八元组+figquota2", 2, "高"),
    ("N=∞ 高冲突（已有）", "seam2_1", "八元组", None, "高"),
]


def counts(tag: str) -> list[int]:
    """`C` 的**命中条数**（不是裸正则：`defect_axes.detect` 会筛掉「图像/影像」这类假阳性）。"""
    d = Q.BASE / tag
    out = []
    for f in sorted(d.glob("s*c*.md")):
        if ".skel" in f.name or ".meta" in f.name:
            continue
        out.append(D.detect(f.read_text(encoding="utf-8-sig"))["n"]["C"])
    return out


def boot_med(xs: list[float]) -> tuple[float, float]:
    rng = random.Random(SEED)
    n = len(xs)
    ms = sorted(st.median([xs[rng.randrange(n)] for _ in range(n)]) for _ in range(BOOT))
    return ms[int(0.025 * BOOT)], ms[int(0.975 * BOOT) - 1]


def boot_diff(xs: list[float], ys: list[float]) -> tuple[float, float]:
    rng = random.Random(SEED)
    nx, ny = len(xs), len(ys)
    ds = sorted(st.median([xs[rng.randrange(nx)] for _ in range(nx)])
                - st.median([ys[rng.randrange(ny)] for _ in range(ny)]) for _ in range(BOOT))
    return ds[int(0.025 * BOOT)], ds[int(0.975 * BOOT) - 1]


def main() -> int:
    rows, table = {}, {}
    print("%-18s %-22s %3s %6s %10s %8s %8s %7s" %
          ("臂", "fill", "n", "C中位", "C均值", "计数中位", "计数P90", "零%"))
    for label, tag, fill, quota, conf in ARMS:
        r = Q.load(tag)
        if not r:
            print("%-18s %-22s 无稿" % (label, tag))
            continue
        c = Q.col(r, "C")
        cn = counts(tag)
        lo, hi = boot_med(c)
        rows[tag] = {"label": label, "fill": fill, "quota": quota, "conflict": conf,
                     "n": len(r), "C_med": st.median(c), "C_mean": st.mean(c),
                     "C_ci": [lo, hi], "cnt_med": st.median(cn), "cnt_mean": st.mean(cn),
                     "cnt_p90": sorted(cn)[int(0.9 * len(cn)) - 1],
                     "zero_frac": sum(1 for x in c if x == 0) / len(c)}
        v = rows[tag]
        print("%-18s %-22s %3d %6.2f %10.2f %8.1f %8d %6.1f%%" %
              (label, fill, v["n"], v["C_med"], v["C_mean"], v["cnt_med"], v["cnt_p90"],
               v["zero_frac"] * 100))

    print("\n-- 预注册判据（plans/252 §五）--")
    lo_lists = {t: Q.col(Q.load(t), "C") for _, t, _, _, _ in ARMS if Q.load(t)}
    lo_c = {t: counts(t) for _, t, _, _, c in ARMS if c == "低" and Q.load(t)}

    # L2 单调性（低冲突）：N=0 < N=2 < ∞
    if all(t in lo_c for t in ("a_p8_n0_low", "a_p8_n2_low", "a_p8_ninf_low")):
        m0 = st.median(lo_c["a_p8_n0_low"])
        m2 = st.median(lo_c["a_p8_n2_low"])
        mi = st.median(lo_c["a_p8_ninf_low"])
        print("L2 单调性（计数中位，低冲突）：N=0 %.1f  N=2 %.1f  N=∞ %.1f ⇒ %s"
              % (m0, m2, mi, "成立" if (m0 < m2 < mi) else "**不成立**"))
        d, (dlo, dhi) = m2 - m0, boot_diff(lo_lists["a_p8_n2_low"], lo_lists["a_p8_n0_low"])
        print("   N=2 − N=0（C 率）：%+.2f  CI[%+.2f,%+.2f]" % (d, dlo, dhi))
    # L3 N=0 vs ∞
    if "a_p8_ninf_low" in lo_lists:
        d, (dlo, dhi) = st.median(lo_lists["a_p8_ninf_low"]) - st.median(lo_lists["a_p8_n0_low"]), \
            boot_diff(lo_lists["a_p8_ninf_low"], lo_lists["a_p8_n0_low"])
        print("L3 N=∞ − N=0（C 率）：%+.2f  CI[%+.2f,%+.2f]  （预注册 MDE 1.48）" % (d, dlo, dhi))
    # L4 冲突上溢
    for q in (1, 2):
        a, b = "a_p8_n%d_low" % q, "a_p8_n%d_high" % q
        if a in lo_lists and b in lo_lists:
            d, (dlo, dhi) = st.median(lo_lists[b]) - st.median(lo_lists[a]), \
                boot_diff(lo_lists[b], lo_lists[a])
            print("L4 高−低 N=%d（C 率）：%+.2f  CI[%+.2f,%+.2f]" % (q, d, dlo, dhi))
    if "a_p8_n2_high" in lo_lists:
        print("   高冲突 N=2 是否越过上限 2.0/千字：中位 %.2f" % st.median(lo_lists["a_p8_n2_high"]))

    out = ROOT / "results" / "qa_p8_ladder.json"
    out.write_text(json.dumps({"arms": rows, "seed": SEED, "boot": BOOT},
                              ensure_ascii=False, indent=1), encoding="utf-8", newline="")
    print("\n→ results/qa_p8_ladder.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
