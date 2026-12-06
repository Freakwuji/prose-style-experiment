# -*- coding: utf-8 -*-
"""`plans/473`：第三题剂量阶梯第三点（4800），判 `C3` 是否跟剂量走（零额外调用）。"""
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
ARMS = [("Q3 @2400", "a_q5_s3_cg24"), ("Q3 @3600", "a_q5_s3_cg36"), ("Q3 @4800", "a_q5_s3_cg48")]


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
            "O3c_med": st.median([r["O3c"] for r in rows])}


def mde_prop(a, b, key):
    return 2.8 * math.sqrt(a[key] * (1 - a[key]) / a["n"] + b[key] * (1 - b[key]) / b["n"])


def main() -> int:
    res = {k: stat(t) for k, t in ARMS}
    print("%-12s %4s %8s %7s %7s %8s %8s %8s %8s %8s" %
          ("臂", "n", "中位", "偏短", "偏长", "C3命中", "C3均值", "长度门", "干净稿", "严格率"))
    for k, _ in ARMS:
        r = res[k]
        print("%-12s %4d %8.1f %6.1f%% %6.1f%% %7.1f%% %8.2f %7.1f%% %7.1f%% %7.1f%%" %
              (k, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"], 100 * r["c3_flag"],
               r["c3_sum"], 100 * r["gate"], 100 * r["clean"], 100 * r["strict"]))

    a, b = res["Q3 @3600"], res["Q3 @4800"]
    print("\n—— 4800 相对 3600 ——")
    mm = 2.8 * math.sqrt((1.253 * a["sd_len"]) ** 2 / a["n"] + (1.253 * b["sd_len"]) ** 2 / b["n"])
    dm = b["med_len"] - a["med_len"]
    print("中位 %6.1f → %6.1f（Δ %+7.1f，MDE %5.1f，z %+.2f）" % (a["med_len"], b["med_len"], dm, mm, dm / mm))
    for key, label in (("short", "偏短"), ("long", "偏长"), ("c3_flag", "C3"), ("gate", "长度门"),
                       ("clean", "干净稿"), ("strict", "严格率")):
        d = b[key] - a[key]
        m = mde_prop(a, b, key)
        print("%-6s %5.1f%% → %5.1f%%（Δ %+6.1fpp，MDE %5.1fpp，z %+.2f）"
              % (label, 100 * a[key], 100 * b[key], 100 * d, 100 * m, d / m if m else 0))
    print("弹性 e(3600→4800) = %+.4f（ln1.333 = %.4f）"
          % (math.log(b["med_len"] / a["med_len"]) / math.log(4800 / 3600), math.log(4800 / 3600)))

    print("\n—— 判据 ——")
    print("J1（偏短 ≤ 12%%）：%.1f%% ⇒ %s" % (100 * b["short"], "成立" if b["short"] <= 0.12 else "**未成立**"))
    print("J2（长度门 ≥ 76%%）：%.1f%% ⇒ %s" % (100 * b["gate"], "成立" if b["gate"] >= 0.76 else "**未成立**"))
    ok3 = 700 <= b["med_len"] <= 800
    print("J3（中位 700–800）：%.1f ⇒ %s" % (b["med_len"], "成立" if ok3 else "**未成立**"))
    print("J4（严格率 ≥ 38%%）：%.1f%% ⇒ %s" % (100 * b["strict"], "成立" if b["strict"] >= 0.38 else "**未能证明**"))
    print("J5（偏长 ≤ 18%%）：%.1f%% ⇒ %s" % (100 * b["long"], "成立" if b["long"] <= 0.18 else "**未成立**"))
    c3 = [res["Q3 @2400"]["c3_flag"], res["Q3 @3600"]["c3_flag"], res["Q3 @4800"]["c3_flag"]]
    if c3[2] >= 0.40:
        v6 = "剂量↑ C3 单调升（代价是真的）"
    elif c3[2] <= 0.33:
        v6 = "非单调（两点差是噪声，A49 的『代价』降级）"
    else:
        v6 = "未能判定"
    print("J6（C3 三点 2400/3600/4800）= %.1f%% / %.1f%% / %.1f%% ⇒ %s"
          % (100 * c3[0], 100 * c3[1], 100 * c3[2], v6))

    (ROOT / "results" / "qa_q3_s3_dose3.json").write_text(
        json.dumps({"arms": res}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_q3_s3_dose3.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
