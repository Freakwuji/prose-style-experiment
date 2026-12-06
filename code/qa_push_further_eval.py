# -*- coding: utf-8 -*-
"""`plans/468`：在 `conn1g`@2400 的最好那格上再往前推（句数窗口 vs 剂量加码，零额外调用）。"""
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
ARMS = [("第一批 conn1g@2400", "a_q4_s3_cg24"),
        ("复验 conn1g@2400", "a_q4_s3_cg24_rep"),
        ("conn1g@2400+40–45句", "a_q4_s3_cg24_s40"),
        ("conn1g@2800", "a_q4_s3_cg28")]


def stat(tag):
    d = ROOT / "results" / "pool_n19" / tag
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % SC))]
    n = len(rows)
    lens = [r["len"] for r in rows]
    q = st.quantiles(lens, n=4) if n > 3 else [0, 0, 0]
    return {"n": n, "med_len": st.median(lens), "sd_len": st.pstdev(lens),
            "q1": q[0], "q3": q[2],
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
    pooled = {"n": res["第一批 conn1g@2400"]["n"] + res["复验 conn1g@2400"]["n"]}
    for key in ("short", "long", "c3_flag", "gate", "clean", "strict"):
        a, b = res["第一批 conn1g@2400"], res["复验 conn1g@2400"]
        pooled[key] = (a[key] * a["n"] + b[key] * b["n"]) / pooled["n"]
    pooled["med_len"] = (res["第一批 conn1g@2400"]["med_len"] + res["复验 conn1g@2400"]["med_len"]) / 2
    pooled["sd_len"] = res["复验 conn1g@2400"]["sd_len"]

    print("%-22s %4s %8s %6s %6s %7s %7s %8s %8s %8s %8s" %
          ("臂", "n", "中位", "Q1", "Q3", "偏短", "偏长", "C3命中", "长度门", "干净稿", "严格率"))
    for k, _ in ARMS:
        r = res[k]
        print("%-22s %4d %8.1f %6.0f %6.0f %6.1f%% %6.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%%" %
              (k, r["n"], r["med_len"], r["q1"], r["q3"], 100 * r["short"], 100 * r["long"],
               100 * r["c3_flag"], 100 * r["gate"], 100 * r["clean"], 100 * r["strict"]))
    print("%-22s %4d %8.1f %6s %6s %6.1f%% %6.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%%" %
          ("【合并基线】", pooled["n"], pooled["med_len"], "—", "—", 100 * pooled["short"],
           100 * pooled["long"], 100 * pooled["c3_flag"], 100 * pooled["gate"],
           100 * pooled["clean"], 100 * pooled["strict"]))

    print("\n—— 相对合并基线 ——")
    for k in ("conn1g@2400+40–45句", "conn1g@2800"):
        b = res[k]
        d = b["med_len"] - pooled["med_len"]
        m = 2.8 * math.sqrt((1.253 * pooled["sd_len"]) ** 2 / pooled["n"]
                            + (1.253 * b["sd_len"]) ** 2 / b["n"])
        print("%-22s Δ中位 %+7.1f（MDE %6.1f，z %+.2f）" % (k, d, m, d / m if m else 0))
        for key, label in (("short", "偏短"), ("long", "偏长"), ("c3_flag", "C3"),
                           ("gate", "长度门"), ("clean", "干净稿"), ("strict", "严格率")):
            dd = b[key] - pooled[key]
            mm = mde_prop(pooled, b, key)
            print("    %-6s %5.1f%% → %5.1f%%（Δ %+6.1fpp，MDE %5.1fpp，z %+.2f）"
                  % (label, 100 * pooled[key], 100 * b[key], 100 * dd, 100 * mm, dd / mm if mm else 0))

    print("\n—— 判据（两臂分别判）——")
    for k in ("conn1g@2400+40–45句", "conn1g@2800"):
        r = res[k]
        print("【%s】" % k)
        print("  J1 偏短 ≤ 12%%：%.1f%% ⇒ %s" % (100 * r["short"], "成立" if r["short"] <= 0.12 else "**未成立**"))
        print("  J2 长度门 ≥ 80%%：%.1f%% ⇒ %s" % (100 * r["gate"], "成立" if r["gate"] >= 0.80 else "**未成立**"))
        ok3 = 700 <= r["med_len"] <= 800
        print("  J3 中位 700–800：%.1f ⇒ %s" % (r["med_len"], "成立" if ok3 else "**未成立**"))
        print("  J4 C3 ≤ 36%%：%.1f%% ⇒ %s" % (100 * r["c3_flag"], "成立" if r["c3_flag"] <= 0.36 else "**未能证明**"))
        print("  J5 严格率 ≥ 40%%：%.1f%% ⇒ %s" % (100 * r["strict"], "成立" if r["strict"] >= 0.40 else "**未能证明**"))

    ds = res["conn1g@2400+40–45句"]["med_len"] - pooled["med_len"]
    dd = res["conn1g@2800"]["med_len"] - pooled["med_len"]
    print("\nJ6（两个杠杆不同价）|%.1f − %.1f| = %.1f ⇒ %s"
          % (ds, dd, abs(ds - dd), "成立" if abs(ds - dd) >= 40 else "**未能分出**"))

    (ROOT / "results" / "qa_push_further_eval.json").write_text(
        json.dumps({"arms": res, "pooled": pooled}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_push_further_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
