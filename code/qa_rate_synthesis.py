# -*- coding: utf-8 -*-
"""`plans/463`：把 A 线所有"同题面、同剂量"的 `state` vs `conn1h` 配对格汇总成账本（零额外调用）。

对每一格输出：中位长度、`C3` 命中率、长度门、干净稿、严格率、**字/pp**、Δ 与 MDE。
再做两件描述性的事（R12/R17：MDE 由脚本打印，"数学必然"式断言须给 3 个数值例）：
  1. 税率与净收益（Δ严格率）的秩相关；
  2. 一条**描述性**决策规则：`conn1h` 只在税率低于阈值时用。
"""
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

# (标签, 场景, state tag, conn1h tag, 剂量)
CELLS = [
    ("s1 新题 @2400", 1, "a_q2_s1_c_2400", "a_sk_conn1h_s1_2400", 2400),
    ("s1 新题 @3600", 1, "a_q2_s1_c36", "a_q2_s1_ch36", 3600),
    ("s2 原题 @1200", 2, "a_p17_s2_base", "a_sk_conn1h_s23_1200", 1200),
    ("s2 新题 @1200", 2, "a_q5_s2_c", "a_q5_s2_ch", 1200),
    ("s3 原题 @1200", 3, "a_p18_s3_base", "a_sk_conn1h_s23_1200", 1200),
    ("s3 新题 @1200", 3, "a_q4_s3_c", "a_q4_s3_ch", 1200),
    ("s3 新题 @1800", 3, "a_q4_s3_c18", "a_q4_s3_ch18", 1800),
    ("s4 第三题 @1200（conn1g 无从对照，略）", 4, "a_q3_s4_c", "a_sk_conn1h_s4_1200", 1200),
]


def stat(tag, scene):
    d = ROOT / "results" / "pool_n19" / tag
    files = sorted(d.glob("s%dc*.md" % scene))
    if not files:
        raise SystemExit("缺文件：%s / s%d" % (tag, scene))
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in files]
    n = len(rows)
    lens = [r["len"] for r in rows]
    return {"n": n, "med_len": st.median(lens),
            "short": sum(1 for r in rows if r["len"] < 600) / n,
            "c3_flag": sum(1 for r in rows if r["C3"] != 0) / n,
            "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
            "clean": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0) / n,
            "strict": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0
                          and EDGE_LO <= r["O3c"] <= EDGE_HI) / n}


def mde_prop(a, b, key):
    return 2.8 * math.sqrt(a[key] * (1 - a[key]) / a["n"] + b[key] * (1 - b[key]) / b["n"])


def spearman(xs, ys):
    def rank(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        for pos, i in enumerate(order):
            r[i] = pos + 1.0
        return r
    rx, ry = rank(xs), rank(ys)
    mx, my = st.mean(rx), st.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den else float("nan")


def main() -> int:
    rows = []
    print("%-24s %4s %8s %6s %7s %8s %8s %8s %8s %8s" %
          ("格", "剂量", "中位", "偏短", "ΔC3", "字/pp", "Δ干净", "Δ严格", "ΔMDE", "z"))
    for label, scene, st_tag, ch_tag, dose in CELLS:
        a = stat(st_tag, scene)
        b = stat(ch_tag, scene)
        d_len = b["med_len"] - a["med_len"]
        d_c3 = 100 * (b["c3_flag"] - a["c3_flag"])
        rate = d_len / d_c3 if d_c3 else float("nan")
        mde = 100 * mde_prop(a, b, "strict")
        d_str = 100 * (b["strict"] - a["strict"])
        rows.append({"cell": label, "scene": scene, "dose": dose, "base": a, "ch": b,
                     "rate": rate, "d_c3": d_c3, "d_strict": d_str, "mde_strict": mde,
                     "d_clean": 100 * (b["clean"] - a["clean"]),
                     "d_gate": 100 * (b["gate"] - a["gate"])})
        print("%-24s %5d %8.1f %5.1f%% %+7.1fpp %8.2f %+7.1fpp %+7.1fpp %7.1fpp %+5.2f" %
              (label, dose, b["med_len"], 100 * b["short"], d_c3, rate,
               rows[-1]["d_clean"], d_str, mde, d_str / mde if mde else 0))

    ok = [r for r in rows if not math.isnan(r["rate"])]
    print("\n—— 描述性关系（n=%d 格，**不得当定律**）——" % len(ok))
    rates = [r["rate"] for r in ok]
    dstrict = [r["d_strict"] for r in ok]
    print("税率 范围 %.2f – %.2f（中位 %.2f）" % (min(rates), max(rates), st.median(rates)))
    print("Δ严格率 范围 %+.1f – %+.1fpp" % (min(dstrict), max(dstrict)))
    print("Spearman(税率, Δ严格率) = %+.3f" % spearman(rates, dstrict))
    dc3 = [r["d_c3"] for r in ok]
    print("Spearman(ΔC3, Δ严格率) = %+.3f" % spearman(dc3, dstrict))
    base_c3 = [100 * r["base"]["c3_flag"] for r in ok]
    print("Spearman(基线 C3, ΔC3) = %+.3f" % spearman(base_c3, dc3))

    print("\n—— 描述性决策规则：税率阈值扫一遍 ——")
    for thr in (2.0, 3.0, 4.0, 5.0, 8.0):
        use = [r for r in ok if r["rate"] <= thr]
        skip = [r for r in ok if r["rate"] > thr]
        if not use or not skip:
            print("阈值 %.1f：一例为空（无法比）" % thr)
            continue
        gain_use = st.mean([r["d_strict"] for r in use])
        gain_skip = st.mean([r["d_strict"] for r in skip])
        print("阈值 %.1f 字/pp：用 %d 格（平均 Δ严格率 %+.1fpp）／不用 %d 格（%+.1fpp）"
              % (thr, len(use), gain_use, len(skip), gain_skip))

    print("\n—— R17：三个数值例（规则不是\"数学必然\"）——")
    for r in sorted(ok, key=lambda x: x["rate"])[:2] + sorted(ok, key=lambda x: x["rate"])[-2:]:
        print("%s：税率 %.2f ⇒ Δ严格率 %+.1fpp（MDE %.1f，z %.2f）"
              % (r["cell"], r["rate"], r["d_strict"], r["mde_strict"],
                 r["d_strict"] / r["mde_strict"] if r["mde_strict"] else 0))

    (ROOT / "results" / "qa_rate_synthesis.json").write_text(
        json.dumps({"cells": rows, "spearman": {"rate_strict": spearman(rates, dstrict)}},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_rate_synthesis.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
