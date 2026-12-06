# -*- coding: utf-8 -*-
"""`plans/475`：拆掉 `conn1g` 的收尾句规则（c1）与零形式回指（c2），看 `C3` 是否降（零额外调用）。"""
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
ARMS = [("对照 conn1g", "a_q5_s3_cg36"),
        ("c1 拆收尾句", "a_q5_s3_cg36_c1"),
        ("c2 拆零形式", "a_q5_s3_cg36_c2")]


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
            "c3_sum": sum(r["C3"] for r in rows) / n,
            "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
            "clean": len(clean) / n, "strict": len(strict) / n,
            "clean_share": (len(strict) / len(clean)) if clean else 0.0,
            "O3c_med": st.median([r["O3c"] for r in rows]),
            "S1_med": st.median([r["S1"] for r in rows])}


def mde_prop(a, b, key):
    return 2.8 * math.sqrt(a[key] * (1 - a[key]) / a["n"] + b[key] * (1 - b[key]) / b["n"])


def main() -> int:
    res = {k: stat(t) for k, t in ARMS}
    print("%-14s %4s %7s %7s %7s %8s %8s %8s %8s %8s %8s" %
          ("臂", "n", "中位", "偏短", "偏长", "C3命中", "C3均值", "长度门", "干净稿", "严格率", "内带率"))
    for k, _ in ARMS:
        r = res[k]
        print("%-14s %4d %7.1f %6.1f%% %6.1f%% %7.1f%% %8.2f %7.1f%% %7.1f%% %7.1f%% %7.1f%%" %
              (k, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"], 100 * r["c3_flag"],
               r["c3_sum"], 100 * r["gate"], 100 * r["clean"], 100 * r["strict"],
               100 * r["clean_share"]))
    for k, _ in ARMS:
        print("   %-12s O3c中位 %6.2f   S1中位 %5.2f" % (k, res[k]["O3c_med"], res[k]["S1_med"]))

    base = res["对照 conn1g"]
    print("\n—— 相对对照 ——")
    for k in ("c1 拆收尾句", "c2 拆零形式"):
        b = res[k]
        for key, label in (("c3_flag", "C3"), ("clean", "干净稿"), ("strict", "严格率"),
                           ("gate", "长度门"), ("short", "偏短"), ("long", "偏长")):
            d = b[key] - base[key]
            m = mde_prop(base, b, key)
            print("%-12s %-6s %5.1f%% → %5.1f%%（Δ %+6.1fpp，MDE %5.1fpp，z %+.2f）"
                  % (k, label, 100 * base[key], 100 * b[key], 100 * d, 100 * m, d / m if m else 0))
        print()

    c1, c2 = res["c1 拆收尾句"], res["c2 拆零形式"]
    print("—— 判据 ——")
    print("J1（c1 C3 ≤ 30%%）：%.1f%% ⇒ %s" % (100 * c1["c3_flag"], "成立" if c1["c3_flag"] <= 0.30 else "**未能证明**"))
    print("J2（c1 内带率 ≥ 65%%）：%.1f%% ⇒ %s"
          % (100 * c1["clean_share"], "成立" if c1["clean_share"] >= 0.65 else "**未能证明**"))
    print("J3（c1 干净稿 ≥ 55%%）：%.1f%% ⇒ %s" % (100 * c1["clean"], "成立" if c1["clean"] >= 0.55 else "**未能证明**"))
    print("J4（c1 严格率 ≥ 40%%）：%.1f%% ⇒ %s" % (100 * c1["strict"], "成立" if c1["strict"] >= 0.40 else "**未能证明**"))
    d5 = c2["c3_flag"] - base["c3_flag"]
    print("J5（c2 vs 对照 C3 差 ≥ 8pp）：%+.1fpp ⇒ %s"
          % (100 * d5, "成立" if abs(d5) >= 0.08 else "**未能分出**"))
    ok6 = all(660 <= res[k]["med_len"] <= 740 for k in ("c1 拆收尾句", "c2 拆零形式"))
    print("J6（两臂中位 660–740）：%.1f / %.1f ⇒ %s"
          % (c1["med_len"], c2["med_len"], "成立" if ok6 else "**未成立**"))
    d7 = c2["c3_flag"] - c1["c3_flag"]
    print("J7（c1 与 c2 的 C3 差 ≥ 8pp）：%+.1fpp ⇒ %s"
          % (100 * d7, "成立" if abs(d7) >= 0.08 else "**未能分出**"))

    (ROOT / "results" / "qa_skel_clause_ablation.json").write_text(
        json.dumps({"arms": res}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_skel_clause_ablation.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
