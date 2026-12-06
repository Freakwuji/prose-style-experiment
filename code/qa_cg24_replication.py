# -*- coding: utf-8 -*-
"""`plans/467`：复验 `conn1g`@2400 的严格率（两批独立、不合并夸效应，零额外调用）。"""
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
import qa_compare as CMP       # noqa: E402

EDGE_LO, EDGE_HI = 39.13, 78.26
SC = 3
ARMS = [("第一批 a_q4_s3_cg24", "a_q4_s3_cg24"), ("复验 a_q4_s3_cg24_rep", "a_q4_s3_cg24_rep")]


def stat(tag):
    d = ROOT / "results" / "pool_n19" / tag
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % SC))]
    n = len(rows)
    lens = [r["len"] for r in rows]
    return {"n": n, "med_len": st.median(lens), "sd_len": st.pstdev(lens),
            "short": sum(1 for r in rows if r["len"] < 600) / n,
            "long": sum(1 for r in rows if r["len"] > 900) / n,
            "c3_flag": sum(1 for r in rows if r["C3"] != 0) / n,
            "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
            "clean": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0) / n,
            "strict": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0
                          and EDGE_LO <= r["O3c"] <= EDGE_HI) / n,
            "strict_n": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0
                            and EDGE_LO <= r["O3c"] <= EDGE_HI),
            "O3c_med": st.median([r["O3c"] for r in rows])}


def mde_prop(a, b, key):
    return 2.8 * math.sqrt(a[key] * (1 - a[key]) / a["n"] + b[key] * (1 - b[key]) / b["n"])


def main() -> int:
    res = {k: stat(t) for k, t in ARMS}
    print("%-24s %4s %8s %7s %7s %8s %8s %8s %8s %6s" %
          ("臂", "n", "中位", "偏短", "偏长", "C3命中", "长度门", "干净稿", "严格率", "严格数"))
    for k, _ in ARMS:
        r = res[k]
        print("%-24s %4d %8.1f %6.1f%% %6.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%% %6d" %
              (k, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"], 100 * r["c3_flag"],
               100 * r["gate"], 100 * r["clean"], 100 * r["strict"], r["strict_n"]))

    a, b = res["第一批 a_q4_s3_cg24"], res["复验 a_q4_s3_cg24_rep"]
    print("\n—— 两批一致性（差值 vs MDE）——")
    for key, label in (("strict", "严格率"), ("clean", "干净稿"), ("gate", "长度门"), ("c3_flag", "C3")):
        d = b[key] - a[key]
        m = mde_prop(a, b, key)
        print("%-6s %5.1f%% vs %5.1f%%（Δ %+6.1fpp，MDE %5.1fpp，z %+.2f）"
              % (label, 100 * a[key], 100 * b[key], 100 * d, 100 * m, d / m if m else 0))

    print("\n—— 判据 ——")
    print("J1（复验严格率 ≥ 35%%）：%.1f%% ⇒ %s" % (100 * b["strict"], "成立" if b["strict"] >= 0.35 else "**未成立**"))
    print("J2（复验干净稿 ≥ 45%%）：%.1f%% ⇒ %s" % (100 * b["clean"], "成立" if b["clean"] >= 0.45 else "**未成立**"))
    ok3 = 660 <= b["med_len"] <= 780
    print("J3（复验中位 660–780）：%.1f ⇒ %s" % (b["med_len"], "成立" if ok3 else "**未成立**"))
    print("J4（复验 C3 ≤ 38%%）：%.1f%% ⇒ %s" % (100 * b["c3_flag"], "成立" if b["c3_flag"] <= 0.38 else "**未能证明**"))
    m = mde_prop(a, b, "strict")
    print("J5（两批差 ≤ 一个 MDE）：|Δ| %.1fpp ≤ MDE %.1fpp ⇒ %s"
          % (100 * abs(b["strict"] - a["strict"]), 100 * m,
             "成立" if abs(b["strict"] - a["strict"]) <= m else "**未成立**"))

    n_tot = a["n"] + b["n"]
    k_tot = a["strict_n"] + b["strict_n"]
    p = k_tot / n_tot
    lo, hi = CMP.wilson(k_tot, n_tot)
    print("\nJ6（只作描述）：两批合并 n=%d，严格率 %.1f%%（Wilson 95%% [%.1f%%, %.1f%%]）"
          % (n_tot, 100 * p, 100 * lo, 100 * hi))
    print("     人类（n=399）严格率 42.61%%；合并区间是否覆盖人类：%s"
          % ("是" if lo <= 0.4261 <= hi else "否"))

    (ROOT / "results" / "qa_cg24_replication.json").write_text(
        json.dumps({"arms": res, "pooled": {"n": n_tot, "strict": p, "wilson": [lo, hi]}},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_cg24_replication.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
