# -*- coding: utf-8 -*-
"""`plans/448`：抑制句臂 vs 对照臂（零额外调用）。"""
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
ARMS = [("对照 无抑制句", "a_q2_s1_c_2400"), ("本批 有抑制句", "a_q2_s1_2400_c3")]


def stat(tag, scene=1):
    d = ROOT / "results" / "pool_n19" / tag
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % scene))]
    n = len(rows)
    lens = [r["len"] for r in rows]
    o3 = [r["O3c"] for r in rows]
    out = {"n": n, "med_len": st.median(lens), "O3c_med": st.median(o3),
           "c3_flag": sum(1 for r in rows if r["C3"] != 0) / n,
           "short": sum(1 for r in rows if r["len"] < 600) / n,
           "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
           "clean": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0) / n,
           "strict": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0
                         and EDGE_LO <= r["O3c"] <= EDGE_HI) / n,
           "C3_mean": st.mean([r["C3"] for r in rows])}
    return out


def main() -> int:
    res = {k: stat(t) for k, t in ARMS}
    print("%-14s %5s %8s %8s %8s %8s %8s %8s %8s" %
          ("臂", "n", "中位长度", "偏短", "C3命中", "C3均值", "长度门", "干净稿", "严格率"))
    for k, _ in ARMS:
        r = res[k]
        print("%-14s %5d %8.1f %7.1f%% %7.1f%% %8.2f %7.1f%% %7.1f%% %7.1f%%" %
              (k, r["n"], r["med_len"], 100 * r["short"], 100 * r["c3_flag"], r["C3_mean"],
               100 * r["gate"], 100 * r["clean"], 100 * r["strict"]))

    a, b = res["对照 无抑制句"], res["本批 有抑制句"]
    for key, label in (("c3_flag", "C3 命中率"), ("strict", "严格率"),
                       ("clean", "干净稿"), ("gate", "长度门")):
        d = b[key] - a[key]
        mde = 2.8 * math.sqrt(a[key] * (1 - a[key]) / a["n"] + b[key] * (1 - b[key]) / b["n"])
        print("%-10s %.1f%% → %.1f%%（Δ %+.1fpp，MDE %.1fpp，z %.2f）"
              % (label, 100 * a[key], 100 * b[key], 100 * d, 100 * mde,
                 abs(d) / mde if mde else 0))
    d_len = b["med_len"] - a["med_len"]
    print("中位长度  %.1f → %.1f（Δ %+.1f）" % (a["med_len"], b["med_len"], d_len))

    print("\n—— 判据 ——")
    print("J1（C3 命中率 ≤ 20%%）：%.1f%% ⇒ %s"
          % (100 * b["c3_flag"], "成立" if b["c3_flag"] <= 0.20 else "**未能证明**"))
    print("J2（严格率 ≥ 20%%）：%.1f%% ⇒ %s"
          % (100 * b["strict"], "成立" if b["strict"] >= 0.20 else "**未能证明**"))
    print("J3（中位长度 ≥ 600）：%.1f ⇒ %s"
          % (b["med_len"], "成立" if b["med_len"] >= 600 else "**未成立**"))
    print("J4（O3c 中位在带内）：%.2f ⇒ %s"
          % (b["O3c_med"], "成立" if EDGE_LO <= b["O3c_med"] <= EDGE_HI else "**未成立**"))

    (ROOT / "results" / "qa_c3_guard_eval.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_c3_guard_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
