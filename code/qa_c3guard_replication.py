# -*- coding: utf-8 -*-
"""`plans/470`：复验"禁令式守卫把偏短压到 5.8%"（两批独立，零额外调用）。"""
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
ARMS = [("第一批 c3守卫", "a_q4_s3_cg24_c3"), ("复验 c3守卫", "a_q4_s3_cg24_c3_rep")]


def stat(tag):
    d = ROOT / "results" / "pool_n19" / tag
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % SC))]
    n = len(rows)
    lens = [r["len"] for r in rows]
    gate = [r for r in rows if 600 <= r["len"] <= 900]
    clean = [r for r in gate if r["C3"] == 0]
    strict = [r for r in clean if EDGE_LO <= r["O3c"] <= EDGE_HI]
    return {"n": n, "med_len": st.median(lens), "sd_len": st.pstdev(lens),
            "short": sum(1 for r in rows if r["len"] < 600) / n,
            "long": sum(1 for r in rows if r["len"] > 900) / n,
            "c3_flag": sum(1 for r in rows if r["C3"] != 0) / n,
            "gate": len(gate) / n, "clean": len(clean) / n, "strict": len(strict) / n,
            "clean_share": (len(strict) / len(clean)) if clean else 0.0,
            "O3c_med": st.median([r["O3c"] for r in rows])}


def mde_prop(a, b, key):
    return 2.8 * math.sqrt(a[key] * (1 - a[key]) / a["n"] + b[key] * (1 - b[key]) / b["n"])


def main() -> int:
    res = {k: stat(t) for k, t in ARMS}
    print("%-16s %4s %8s %7s %7s %7s %8s %8s %8s %10s %9s" %
          ("臂", "n", "中位", "偏短", "偏长", "C3命中", "长度门", "干净稿", "严格率", "干净稿内带率", "O3c中位"))
    for k, _ in ARMS:
        r = res[k]
        print("%-16s %4d %8.1f %6.1f%% %6.1f%% %6.1f%% %7.1f%% %7.1f%% %7.1f%% %9.1f%% %9.2f" %
              (k, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"], 100 * r["c3_flag"],
               100 * r["gate"], 100 * r["clean"], 100 * r["strict"], 100 * r["clean_share"],
               r["O3c_med"]))

    a, b = res["第一批 c3守卫"], res["复验 c3守卫"]
    print("\n—— 两批一致性 ——")
    for key, label in (("short", "偏短"), ("gate", "长度门"), ("clean", "干净稿"),
                       ("strict", "严格率"), ("c3_flag", "C3")):
        d = b[key] - a[key]
        m = mde_prop(a, b, key)
        print("%-6s %5.1f%% vs %5.1f%%（Δ %+6.1fpp，MDE %5.1fpp，z %+.2f）"
              % (label, 100 * a[key], 100 * b[key], 100 * d, 100 * m, d / m if m else 0))

    print("\n—— 合并（只作描述）——")
    n = a["n"] + b["n"]
    for key, label in (("short", "偏短"), ("gate", "长度门"), ("clean", "干净稿"), ("strict", "严格率")):
        p = (a[key] * a["n"] + b[key] * b["n"]) / n
        print("%-6s 合并 %.1f%%（n=%d）" % (label, 100 * p, n))
    print("中位 合并 %.1f" % ((a["med_len"] + b["med_len"]) / 2))

    print("\n—— 判据 ——")
    print("J1（复验偏短 ≤ 12%%）：%.1f%% ⇒ %s" % (100 * b["short"], "成立" if b["short"] <= 0.12 else "**未成立**"))
    print("J2（复验长度门 ≥ 78%%）：%.1f%% ⇒ %s" % (100 * b["gate"], "成立" if b["gate"] >= 0.78 else "**未成立**"))
    ok3 = 700 <= b["med_len"] <= 790
    print("J3（复验中位 700–790）：%.1f ⇒ %s" % (b["med_len"], "成立" if ok3 else "**未成立**"))
    print("J4（复验严格率 ≥ 38%%）：%.1f%% ⇒ %s" % (100 * b["strict"], "成立" if b["strict"] >= 0.38 else "**未能证明**"))
    mb = mde_prop(a, b, "short")
    print("J5（两批偏短差 ≤ MDE）：|Δ| %.1fpp vs MDE %.1fpp ⇒ %s"
          % (100 * abs(b["short"] - a["short"]), 100 * mb,
             "成立" if abs(b["short"] - a["short"]) <= mb else "**未成立**"))
    print("J6（复验 干净稿内带率 ≤ 72%%）：%.1f%% ⇒ %s"
          % (100 * b["clean_share"], "成立" if b["clean_share"] <= 0.72 else "**未成立**"))

    (ROOT / "results" / "qa_c3guard_replication.json").write_text(
        json.dumps({"arms": res}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_c3guard_replication.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
