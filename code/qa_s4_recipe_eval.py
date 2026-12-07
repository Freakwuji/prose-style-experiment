# -*- coding: utf-8 -*-
"""`plans/478`：s4 题三 × conn1g × 剂量 2400/3600（零额外调用）。"""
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
SC = 4
K_REF, K_A, K_B = "题三state@1200", "conn1g@2400", "conn1g@3600"
ARMS = [(K_REF, "a_q3_s4_c"),
        (K_A, "a_q5_s4_cg24"),
        (K_B, "a_q5_s4_cg36")]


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
            "clean_share": (len(strict) / len(clean)) if clean else 0.0,
            "O3c_med": st.median([r["O3c"] for r in rows])}


def mde_prop(a, b, key):
    return 2.8 * math.sqrt(a[key] * (1 - a[key]) / a["n"] + b[key] * (1 - b[key]) / b["n"])


def main() -> int:
    res = {k: stat(t) for k, t in ARMS}
    print("%-14s %4s %7s %7s %7s %8s %8s %8s %8s %8s %8s" %
          ("臂", "n", "中位", "偏短", "偏长", "C3命中", "长度门", "干净稿", "严格率", "内带率", "O3c中位"))
    for k, _ in ARMS:
        r = res[k]
        print("%-14s %4d %7.1f %6.1f%% %6.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%% %8.2f" %
              (k, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"], 100 * r["c3_flag"],
               100 * r["gate"], 100 * r["clean"], 100 * r["strict"], 100 * r["clean_share"],
               r["O3c_med"]))

    print("\n—— 相对 s4 现最好（题三 state@1200）——")
    ref = res[K_REF]
    for k in (K_A, K_B):
        b = res[k]
        for key, name in (("clean", "干净稿"), ("strict", "严格率"), ("c3_flag", "C3"),
                          ("gate", "长度门"), ("short", "偏短")):
            d = b[key] - ref[key]
            m = mde_prop(ref, b, key)
            print("%-12s %-6s %5.1f%% → %5.1f%%（Δ %+6.1fpp，MDE %5.1fpp，z %+.2f）"
                  % (k, name, 100 * ref[key], 100 * b[key], 100 * d, 100 * m, d / m if m else 0))
        md = b["med_len"] - ref["med_len"]
        mde_med = 2.8 * 1.253 * math.sqrt(ref["sd_len"] ** 2 / ref["n"] + b["sd_len"] ** 2 / b["n"])
        print("%-12s 中位   %5.1f → %5.1f（Δ %+6.1f 字，MDE %5.1f 字，z %+.2f）"
              % (k, ref["med_len"], b["med_len"], md, mde_med, md / mde_med if mde_med else 0))
        print()

    a, b = res[K_A], res[K_B]
    print("—— 剂量阶梯 ——")
    e = math.log(b["med_len"] / a["med_len"]) / math.log(3600 / 2400)
    print("2400→3600：中位 %.1f → %.1f，弹性 e = %+.4f" % (a["med_len"], b["med_len"], e))

    print("\n—— 判据 ——")
    best = max((a, b), key=lambda r: r["med_len"])
    print("J1（较高剂量臂中位 ≥ 690）：%.1f / %.1f ⇒ %s"
          % (a["med_len"], b["med_len"], "成立" if best["med_len"] >= 690 else "**未能证明**"))
    bc = max(a["clean"], b["clean"])
    print("J2（最佳干净稿 ≥ 45%%）：%.1f%% / %.1f%% ⇒ %s"
          % (100 * a["clean"], 100 * b["clean"], "成立" if bc >= 0.45 else "**未能证明**"))
    bs_ = max(a["strict"], b["strict"])
    print("J3（最佳严格率 ≥ 30%%）：%.1f%% / %.1f%% ⇒ %s"
          % (100 * a["strict"], 100 * b["strict"], "成立" if bs_ >= 0.30 else "**未能证明**"))
    ok4 = a["c3_flag"] <= 0.50 and b["c3_flag"] <= 0.50
    print("J4（两臂 C3 都 ≤ 50%%）：%.1f%% / %.1f%% ⇒ %s"
          % (100 * a["c3_flag"], 100 * b["c3_flag"], "成立" if ok4 else "**未成立**"))
    print("J5（3600 中位 > 2400 中位）：%.1f > %.1f ⇒ %s"
          % (b["med_len"], a["med_len"], "成立" if b["med_len"] > a["med_len"] else "**未成立**"))
    bsh = max(a["clean_share"], b["clean_share"])
    print("J6（最佳内带率 ≥ 70%%）：%.1f%% / %.1f%% ⇒ %s"
          % (100 * a["clean_share"], 100 * b["clean_share"], "成立" if bsh >= 0.70 else "**未能证明**"))

    (ROOT / "results" / "qa_s4_recipe_eval.json").write_text(
        json.dumps({"arms": res}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_s4_recipe_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
