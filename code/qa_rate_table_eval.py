# -*- coding: utf-8 -*-
"""`plans/455`：四场景"压 `C3` ↔ 保长度"兑换率表（零额外调用）。"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS      # noqa: E402

EDGE_LO, EDGE_HI = 39.13, 78.26
# 每个场景：**同题面、同剂量**的 state vs conn1h
SCENES = [(1, "a_q2_s1_c_2400", "a_sk_conn1h_s1_2400"),
          (2, "a_p17_s2_base", "a_sk_conn1h_s23_1200"),
          (3, "a_p18_s3_base", "a_sk_conn1h_s23_1200"),
          (4, "a_q3_s4_c", "a_sk_conn1h_s4_1200")]


def stat(tag, scene):
    d = ROOT / "results" / "pool_n19" / tag
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % scene))]
    n = len(rows)
    lens = [r["len"] for r in rows]
    return {"n": n, "med_len": st.median(lens),
            "c3_flag": sum(1 for r in rows if r["C3"] != 0) / n,
            "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
            "clean": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0) / n,
            "strict": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0
                          and EDGE_LO <= r["O3c"] <= EDGE_HI) / n,
            "O3c_med": st.median([r["O3c"] for r in rows])}


def main() -> int:
    out = {}
    print("%-4s %-26s %4s %8s %8s %8s %8s" %
          ("场景", "臂", "n", "中位长度", "C3命中率", "长度门", "严格率"))
    for sc, base_tag, c1_tag in SCENES:
        b = stat(base_tag, sc)
        c = stat(c1_tag, sc)
        out["s%d" % sc] = {"base": b, "conn1h": c}
        for name, r in (("基线 state", b), ("conn1h", c)):
            print("s%-3d %-26s %4d %8.1f %7.1f%% %7.1f%% %7.1f%%" %
                  (sc, name, r["n"], r["med_len"], 100 * r["c3_flag"],
                   100 * r["gate"], 100 * r["strict"]))

    print("\n—— 兑换率：每压 1pp C3 付多少字 ——")
    print("%-4s %10s %10s %10s %10s" % ("场景", "Δ中位", "ΔC3(pp)", "字/pp", "Δ严格率(pp)"))
    rates = {}
    for sc, _, _ in SCENES:
        b, c = out["s%d" % sc]["base"], out["s%d" % sc]["conn1h"]
        d_len = c["med_len"] - b["med_len"]
        d_c3 = 100 * (c["c3_flag"] - b["c3_flag"])
        rate = (d_len / d_c3) if d_c3 else float("nan")
        rates[sc] = rate
        print("s%-3d %10.1f %10.1f %10.2f %10.1f" %
              (sc, d_len, d_c3, rate, 100 * (c["strict"] - b["strict"])))
    print("\n（负号含义：Δ中位 负 = 变短；ΔC3 负 = 压住了；字/pp 正 = 每压 1pp 付出的字数）")

    print("\n—— 判据 ——")
    s2, s3 = out["s2"], out["s3"]
    j1 = s2["conn1h"]["c3_flag"] <= 0.276 and s3["conn1h"]["c3_flag"] <= 0.301
    print("J1（s2 ≤27.6%% 且 s3 ≤30.1%%）：s2 %.1f%% / s3 %.1f%% ⇒ %s"
          % (100 * s2["conn1h"]["c3_flag"], 100 * s3["conn1h"]["c3_flag"],
             "成立" if j1 else "**未能证明**"))
    j2 = all(out["s%d" % sc]["conn1h"]["med_len"] < out["s%d" % sc]["base"]["med_len"]
             and out["s%d" % sc]["conn1h"]["med_len"] >= 500 for sc in (2, 3))
    print("J2（s2/s3 都变短且 ≥500）：s2 %.1f、s3 %.1f ⇒ %s"
          % (s2["conn1h"]["med_len"], s3["conn1h"]["med_len"], "成立" if j2 else "**未成立**"))
    j3 = rates[1] < rates[4]
    print("J3（s1 税率 < s4 税率）：s1 %.2f 字/pp、s4 %.2f 字/pp ⇒ %s"
          % (rates[1], rates[4], "成立" if j3 else "**未复现**"))
    j4 = all(out["s%d" % sc]["conn1h"]["strict"] <= out["s%d" % sc]["base"]["strict"] for sc in (2, 3))
    print("J4（s2/s3 严格率不高于基线）：s2 %.1f%% vs %.1f%%、s3 %.1f%% vs %.1f%% ⇒ %s"
          % (100 * s2["conn1h"]["strict"], 100 * s2["base"]["strict"],
             100 * s3["conn1h"]["strict"], 100 * s3["base"]["strict"],
             "成立" if j4 else "**未成立**（压 C3 帮了某个场景）"))

    (ROOT / "results" / "qa_rate_table_eval.json").write_text(
        json.dumps({"scenes": out, "rates": rates}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_rate_table_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
