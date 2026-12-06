# -*- coding: utf-8 -*-
"""`plans/466`：`conn1h` 那条约束的子句拆分（2400 剂量，零额外调用）。"""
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
ARMS = [("conn1h（两条都留）", "a_q4_s3_ch24"),
        ("conn1hA（去禁代词）", "a_q4_s3_chA24"),
        ("conn1hB（去动作起头）", "a_q4_s3_chB24"),
        ("conn1g（两条都去）", "a_q4_s3_cg24")]


def stat(tag):
    d = ROOT / "results" / "pool_n19" / tag
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % SC))]
    n = len(rows)
    lens = [r["len"] for r in rows]
    return {"n": n, "med_len": st.median(lens), "mean_len": st.mean(lens), "sd_len": st.pstdev(lens),
            "short": sum(1 for r in rows if r["len"] < 600) / n,
            "long": sum(1 for r in rows if r["len"] > 900) / n,
            "c3_flag": sum(1 for r in rows if r["C3"] != 0) / n,
            "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
            "clean": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0) / n,
            "strict": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0
                          and EDGE_LO <= r["O3c"] <= EDGE_HI) / n}


def mde_med(a, b):
    return 2.8 * math.sqrt((1.253 * a["sd_len"]) ** 2 / a["n"] + (1.253 * b["sd_len"]) ** 2 / b["n"])


def main() -> int:
    res = {k: stat(t) for k, t in ARMS}
    print("%-22s %4s %8s %8s %7s %7s %8s %8s %8s %8s" %
          ("臂", "n", "中位", "均值", "偏短", "偏长", "C3命中", "长度门", "干净稿", "严格率"))
    for k, _ in ARMS:
        r = res[k]
        print("%-22s %4d %8.1f %8.1f %6.1f%% %6.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%%" %
              (k, r["n"], r["med_len"], r["mean_len"], 100 * r["short"], 100 * r["long"],
               100 * r["c3_flag"], 100 * r["gate"], 100 * r["clean"], 100 * r["strict"]))

    h, A, B, g = (res["conn1h（两条都留）"], res["conn1hA（去禁代词）"],
                  res["conn1hB（去动作起头）"], res["conn1g（两条都去）"])
    print("\n—— 逐对差（中位）——")
    for label, x, y in (("A − conn1h", A, h), ("B − conn1h", B, h), ("g − conn1h", g, h),
                        ("A − B", A, B), ("g − max(A,B)", g, A if A["med_len"] >= B["med_len"] else B)):
        d = x["med_len"] - y["med_len"]
        m = mde_med(x, y)
        print("%-14s %6.1f vs %6.1f（Δ %+7.1f，MDE %6.1f，z %+.2f）"
              % (label, x["med_len"], y["med_len"], d, m, d / m if m else 0))

    print("\n—— 判据 ——")
    j1 = abs(A["med_len"] - B["med_len"]) >= 60
    print("J1（|A−B| ≥ 60）：%.1f vs %.1f ⇒ |Δ| %.1f ⇒ %s"
          % (A["med_len"], B["med_len"], abs(A["med_len"] - B["med_len"]),
             "成立" if j1 else "**未能分出**"))
    mx = max(A["med_len"], B["med_len"])
    print("J2（max(A,B) ≥ 730）：%.1f ⇒ %s" % (mx, "成立" if mx >= 730 else "**未成立**"))
    print("J3（中位(g) ≥ max(A,B)）：%.1f ≥ %.1f ⇒ %s"
          % (g["med_len"], mx, "成立" if g["med_len"] >= mx else "**未成立**"))
    print("J4（中位(conn1h) ≤ 700）：%.1f ⇒ %s" % (h["med_len"], "成立" if h["med_len"] <= 700 else "**未成立**"))
    print("J5（只报数）：偏长 %.1f%% / %.1f%% / %.1f%% / %.1f%%；C3 %.1f%% / %.1f%% / %.1f%% / %.1f%%"
          % (100 * h["long"], 100 * A["long"], 100 * B["long"], 100 * g["long"],
             100 * h["c3_flag"], 100 * A["c3_flag"], 100 * B["c3_flag"], 100 * g["c3_flag"]))

    (ROOT / "results" / "qa_clause_split_eval.json").write_text(
        json.dumps({"arms": res}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_clause_split_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
