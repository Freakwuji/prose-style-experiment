# -*- coding: utf-8 -*-
"""`plans/472`：第三题上剂量 2400 vs 3600（剂量是否要按题面校准，零额外调用）。"""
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
ARMS = [("Q3 conn1g@2400", "a_q5_s3_cg24"), ("Q3 conn1g@3600", "a_q5_s3_cg36")]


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


def mde_med(a, b):
    return 2.8 * math.sqrt((1.253 * a["sd_len"]) ** 2 / a["n"] + (1.253 * b["sd_len"]) ** 2 / b["n"])


def main() -> int:
    res = {k: stat(t) for k, t in ARMS}
    print("%-18s %4s %8s %7s %7s %8s %8s %8s %8s %9s" %
          ("臂", "n", "中位", "偏短", "偏长", "C3命中", "长度门", "干净稿", "严格率", "内带率"))
    for k, _ in ARMS:
        r = res[k]
        print("%-18s %4d %8.1f %6.1f%% %6.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%% %8.1f%%" %
              (k, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"], 100 * r["c3_flag"],
               100 * r["gate"], 100 * r["clean"], 100 * r["strict"], 100 * r["clean_share"]))

    a = res["Q3 conn1g@2400"]
    b = res["Q3 conn1g@3600"]
    print("\n—— 3600 相对 2400 ——")
    dm = b["med_len"] - a["med_len"]
    mm = mde_med(a, b)
    print("中位 %6.1f → %6.1f（Δ %+7.1f，MDE %5.1f，z %+.2f）" % (a["med_len"], b["med_len"], dm, mm, dm / mm))
    for key, label in (("short", "偏短"), ("long", "偏长"), ("c3_flag", "C3"), ("gate", "长度门"),
                       ("clean", "干净稿"), ("strict", "严格率")):
        d = b[key] - a[key]
        m = mde_prop(a, b, key)
        print("%-6s %5.1f%% → %5.1f%%（Δ %+6.1fpp，MDE %5.1fpp，z %+.2f）"
              % (label, 100 * a[key], 100 * b[key], 100 * d, 100 * m, d / m if m else 0))
    e = math.log(3600 / 2400)
    if a["med_len"] > 0:
        print("弹性 e = %+.4f（ln1.5 = %.4f）" % (math.log(b["med_len"] / a["med_len"]) / e, e))

    print("\n—— 判据 ——")
    print("J1（偏短 ≤ 20%%）：%.1f%% ⇒ %s" % (100 * b["short"], "成立" if b["short"] <= 0.20 else "**未成立**"))
    print("J2（长度门 ≥ 70%%）：%.1f%% ⇒ %s" % (100 * b["gate"], "成立" if b["gate"] >= 0.70 else "**未成立**"))
    ok3 = 680 <= b["med_len"] <= 790
    print("J3（中位 680–790）：%.1f ⇒ %s" % (b["med_len"], "成立" if ok3 else "**未成立**"))
    print("J4（严格率 ≥ 35%%）：%.1f%% ⇒ %s" % (100 * b["strict"], "成立" if b["strict"] >= 0.35 else "**未能证明**"))
    print("J5（C3 ≤ 33%%）：%.1f%% ⇒ %s" % (100 * b["c3_flag"], "成立" if b["c3_flag"] <= 0.33 else "**未能证明**"))
    zs = {"偏短": ((b["short"] - a["short"]) / mde_prop(a, b, "short")),
          "严格率": ((b["strict"] - a["strict"]) / mde_prop(a, b, "strict"))}
    ok6 = any(abs(z) > 1 for z in zs.values())
    print("J6（Δ偏短 或 Δ严格率 |z|>1）：偏短 z %+.2f、严格率 z %+.2f ⇒ %s"
          % (zs["偏短"], zs["严格率"], "成立" if ok6 else "**未能证明**"))

    (ROOT / "results" / "qa_q3_s3_dose.json").write_text(
        json.dumps({"arms": res}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_q3_s3_dose.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
