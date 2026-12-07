# -*- coding: utf-8 -*-
"""`plans/481`：低 `C3` 题面（s3 第五题）× `conn1g` × 剂量 1200/3600/4800。"""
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
ARMS = [("conn1g@1200", "a_q5_s3_cg12_q5"),
        ("conn1g@3600", "a_q5_s3_cg36_q5"),
        ("conn1g@4800", "a_q5_s3_cg48_q5")]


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


def main() -> int:
    res = {k: stat(t) for k, t in ARMS}
    print("%-13s %4s %7s %7s %7s %8s %8s %8s %8s %8s %8s" %
          ("臂", "n", "中位", "偏短", "偏长", "C3命中", "长度门", "干净稿", "严格率", "内带率", "O3c中位"))
    for k, _ in ARMS:
        r = res[k]
        print("%-13s %4d %7.1f %6.1f%% %6.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%% %8.2f" %
              (k, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"], 100 * r["c3_flag"],
               100 * r["gate"], 100 * r["clean"], 100 * r["strict"], 100 * r["clean_share"],
               r["O3c_med"]))

    a, b, c = res["conn1g@1200"], res["conn1g@3600"], res["conn1g@4800"]
    print("\n—— 剂量阶梯与弹性（对 1200 基准）——")
    for name, r, dose in (("3600", b, 3600), ("4800", c, 4800)):
        e = math.log(r["med_len"] / a["med_len"]) / math.log(dose / 1200)
        mde = 2.8 * 1.253 * math.sqrt(a["sd_len"] ** 2 / a["n"] + r["sd_len"] ** 2 / r["n"])
        d = r["med_len"] - a["med_len"]
        print("%-5s 中位 %6.1f → %6.1f（Δ %+6.1f 字，MDE %5.1f，z %+.2f）；e = %+.4f"
              % (name, a["med_len"], r["med_len"], d, mde, d / mde if mde else 0, e))

    print("\n—— 判据 ——")
    best = max((b, c), key=lambda r: r["med_len"])
    print("J1（较优中位 ≥ 660）：%.1f / %.1f ⇒ %s"
          % (b["med_len"], c["med_len"], "成立" if best["med_len"] >= 660 else "**未能证明**"))
    bs_ = min(b["short"], c["short"])
    print("J2（较优偏短 ≤ 30%%）：%.1f%% / %.1f%% ⇒ %s"
          % (100 * b["short"], 100 * c["short"], "成立" if bs_ <= 0.30 else "**未能证明**"))
    bc = max(b["clean"], c["clean"])
    print("J3（较优干净稿 ≥ 45%%）：%.1f%% / %.1f%% ⇒ %s"
          % (100 * b["clean"], 100 * c["clean"], "成立" if bc >= 0.45 else "**未能证明**"))
    bst = max(b["strict"], c["strict"])
    print("J4（较优严格率 ≥ 30%%）：%.1f%% / %.1f%% ⇒ %s"
          % (100 * b["strict"], 100 * c["strict"], "成立" if bst >= 0.30 else "**未能证明**"))
    ok5 = b["c3_flag"] <= 0.40 and c["c3_flag"] <= 0.40
    print("J5（两臂 C3 ≤ 40%%）：%.1f%% / %.1f%% ⇒ %s"
          % (100 * b["c3_flag"], 100 * c["c3_flag"], "成立" if ok5 else "**未成立**"))
    print("J6（4800 中位 > 3600 中位）：%.1f > %.1f ⇒ %s"
          % (c["med_len"], b["med_len"], "成立" if c["med_len"] > b["med_len"] else "**未成立**"))

    (ROOT / "results" / "qa_q5_lowc3_eval.json").write_text(
        json.dumps({"arms": res}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_q5_lowc3_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
