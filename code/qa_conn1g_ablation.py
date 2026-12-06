# -*- coding: utf-8 -*-
"""`plans/465`：`conn1g` × s3 新题 × {1200,1800}，检验"调轻约束是否把长度与弹性还回来"（零额外调用）。"""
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
STEP = math.log(1.5)
ARMS = [("state 1200", "a_q4_s3_c"), ("state 1800", "a_q4_s3_c18"),
        ("conn1h 1200", "a_q4_s3_ch"), ("conn1h 1800", "a_q4_s3_ch18"),
        ("conn1g 1200", "a_q4_s3_cg"), ("conn1g 1800", "a_q4_s3_cg18")]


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
            "O3c_med": st.median([r["O3c"] for r in rows])}


def mde_med(a, b):
    return 2.8 * math.sqrt((1.253 * a["sd_len"]) ** 2 / a["n"] + (1.253 * b["sd_len"]) ** 2 / b["n"])


def mde_prop(a, b, key):
    return 2.8 * math.sqrt(a[key] * (1 - a[key]) / a["n"] + b[key] * (1 - b[key]) / b["n"])


def main() -> int:
    res = {k: stat(t) for k, t in ARMS}
    print("%-12s %4s %8s %7s %7s %8s %8s %8s %8s %8s" %
          ("臂", "n", "中位长度", "偏短", "偏长", "C3命中", "长度门", "干净稿", "严格率", "O3c中位"))
    for k, _ in ARMS:
        r = res[k]
        print("%-12s %4d %8.1f %6.1f%% %6.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%% %8.2f" %
              (k, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"], 100 * r["c3_flag"],
               100 * r["gate"], 100 * r["clean"], 100 * r["strict"], r["O3c_med"]))

    print("\n—— 弹性（1200→1800）——")
    el = {}
    for sk in ("state", "conn1h", "conn1g"):
        a, b = res["%s 1200" % sk], res["%s 1800" % sk]
        e = math.log(b["med_len"] / a["med_len"]) / STEP
        el[sk] = e
        d = b["med_len"] - a["med_len"]
        m = mde_med(a, b)
        print("%-7s %6.1f → %6.1f（Δ %+7.1f，MDE %6.1f，z %.2f），e = %+.4f"
              % (sk, a["med_len"], b["med_len"], d, m, abs(d) / m if m else 0, e))
    print("**e(conn1g) − e(conn1h) = %+.4f**（判据要求 ≥ 0.10）" % (el["conn1g"] - el["conn1h"]))
    print("e(conn1g) − e(state) = %+.4f" % (el["conn1g"] - el["state"]))

    print("\n—— conn1g@1200 相对 conn1h@1200 ——")
    a, b = res["conn1h 1200"], res["conn1g 1200"]
    d = b["med_len"] - a["med_len"]
    m = mde_med(a, b)
    print("中位 %6.1f → %6.1f（Δ %+7.1f，MDE %6.1f，z %.2f）"
          % (a["med_len"], b["med_len"], d, m, abs(d) / m if m else 0))
    for key, label in (("short", "偏短"), ("long", "偏长"), ("c3_flag", "C3"), ("gate", "长度门"),
                       ("clean", "干净稿"), ("strict", "严格率")):
        dd = b[key] - a[key]
        mm = mde_prop(a, b, key)
        print("    %-6s %5.1f%% → %5.1f%%（Δ %+6.1fpp，MDE %5.1fpp，z %+.2f）"
              % (label, 100 * a[key], 100 * b[key], 100 * dd, 100 * mm, dd / mm if mm else 0))

    print("\n—— 判据 ——")
    a12, a18 = res["conn1g 1200"], res["conn1g 1800"]
    print("J1（conn1g@1200 中位 ≥ 700）：%.1f ⇒ %s" % (a12["med_len"], "成立" if a12["med_len"] >= 700 else "**未成立**"))
    print("J2（C3 ≤ 35%%）：%.1f%% ⇒ %s" % (100 * a12["c3_flag"], "成立" if a12["c3_flag"] <= 0.35 else "**未能证明**"))
    print("J3（干净稿 ≥ 45%%）：%.1f%% ⇒ %s" % (100 * a12["clean"], "成立" if a12["clean"] >= 0.45 else "**未能证明**"))
    print("J4（严格率 ≥ 30%%）：%.1f%% ⇒ %s" % (100 * a12["strict"], "成立" if a12["strict"] >= 0.30 else "**未能证明**"))
    print("J5（偏短 ≤ 25%%）：%.1f%% ⇒ %s" % (100 * a12["short"], "成立" if a12["short"] <= 0.25 else "**未成立**"))
    print("J6（conn1g@1800 中位 ≥ 740）：%.1f ⇒ %s" % (a18["med_len"], "成立" if a18["med_len"] >= 740 else "**未成立**"))
    print("J7（C3 ≤ 40%%）：%.1f%% ⇒ %s" % (100 * a18["c3_flag"], "成立" if a18["c3_flag"] <= 0.40 else "**未能证明**"))
    print("J8（偏长 ≤ 25%%）：%.1f%% ⇒ %s" % (100 * a18["long"], "成立" if a18["long"] <= 0.25 else "**未能证明**"))
    j9 = (el["conn1g"] - el["conn1h"]) >= 0.10
    print("J9（e(conn1g) − e(conn1h) ≥ 0.10）：%+.4f ⇒ %s"
          % (el["conn1g"] - el["conn1h"], "成立" if j9 else "**未能证明**"))

    (ROOT / "results" / "qa_conn1g_ablation.json").write_text(
        json.dumps({"arms": res, "elasticity": el}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_conn1g_ablation.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
