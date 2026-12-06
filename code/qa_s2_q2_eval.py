# -*- coding: utf-8 -*-
"""`plans/462`：s2 第二题 × {`state`,`conn1h`} × 1200，判定 9.98 字/pp 的属性（零额外调用）。"""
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
SC = 2
ARMS = [("原题 state", "a_p17_s2_base"), ("原题 conn1h", "a_sk_conn1h_s23_1200"),
        ("新题 state", "a_q5_s2_c"), ("新题 conn1h", "a_q5_s2_ch")]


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


def main() -> int:
    res = {k: stat(t) for k, t in ARMS}
    print("%-14s %4s %8s %8s %8s %8s %8s %8s %8s %8s" %
          ("臂", "n", "中位长度", "偏短", "偏长", "C3命中", "长度门", "干净稿", "严格率", "O3c中位"))
    for k, _ in ARMS:
        r = res[k]
        print("%-14s %4d %8.1f %7.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%% %8.2f" %
              (k, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"], 100 * r["c3_flag"],
               100 * r["gate"], 100 * r["clean"], 100 * r["strict"], r["O3c_med"]))

    print("\n—— 题面内的 `conn1h` 效应与税率 ——")
    for scene, b, c in (("原题", res["原题 state"], res["原题 conn1h"]),
                        ("新题", res["新题 state"], res["新题 conn1h"])):
        d_len = c["med_len"] - b["med_len"]
        d_c3 = 100 * (c["c3_flag"] - b["c3_flag"])
        rate = d_len / d_c3 if d_c3 else float("nan")
        print("%s：中位 %6.1f → %6.1f（Δ %+7.1f）；`C3` %5.1f%% → %5.1f%%（Δ %+5.1fpp）；字/pp = %+6.2f"
              % (scene, b["med_len"], c["med_len"], d_len,
                 100 * b["c3_flag"], 100 * c["c3_flag"], d_c3, rate))
        for key, label in (("c3_flag", "C3"), ("gate", "长度门"), ("clean", "干净稿"), ("strict", "严格率")):
            d = c[key] - b[key]
            mde = 2.8 * math.sqrt(b[key] * (1 - b[key]) / b["n"] + c[key] * (1 - c[key]) / c["n"])
            print("    %-6s %.1f%% → %.1f%%（Δ %+.1fpp，MDE %.1fpp，z %.2f）"
                  % (label, 100 * b[key], 100 * c[key], 100 * d, 100 * mde,
                     abs(d) / mde if mde else 0))

    b, c = res["新题 state"], res["新题 conn1h"]
    d_len = c["med_len"] - b["med_len"]
    d_c3 = 100 * (c["c3_flag"] - b["c3_flag"])
    rate_new = d_len / d_c3 if d_c3 else float("nan")
    rate_old = (res["原题 conn1h"]["med_len"] - res["原题 state"]["med_len"]) / \
               (100 * (res["原题 conn1h"]["c3_flag"] - res["原题 state"]["c3_flag"]))

    print("\n—— 判据 ——")
    print("J1（新题 conn1h 的 C3 ≤ state − 10pp = %.1f%%）：%.1f%% ⇒ %s"
          % (100 * b["c3_flag"] - 10, 100 * c["c3_flag"],
             "成立" if c["c3_flag"] <= b["c3_flag"] - 0.10 else "**未能证明**"))
    print("J2（新题 conn1h 严格率 ≥ 新题 state）：%.1f%% vs %.1f%% ⇒ %s"
          % (100 * c["strict"], 100 * b["strict"], "成立" if c["strict"] >= b["strict"] else "**未能证明**"))
    print("J3（新题字/pp ≤ 5.0）：%+.2f（原题 %+.2f）⇒ %s"
          % (rate_new, rate_old, "成立" if rate_new <= 5.0 else "**未能证明**"))
    j4 = all(EDGE_LO <= res[k]["O3c_med"] <= EDGE_HI for k in ("新题 state", "新题 conn1h"))
    print("J4（两臂 O3c 中位带内）：%.2f / %.2f ⇒ %s"
          % (b["O3c_med"], c["O3c_med"], "成立" if j4 else "**未能证明**"))
    print("J5（新题 state 干净稿 ≥ 20%%）：%.1f%% ⇒ %s"
          % (100 * b["clean"], "成立" if b["clean"] >= 0.20 else "**未成立**"))

    (ROOT / "results" / "qa_s2_q2_eval.json").write_text(
        json.dumps({"arms": res, "rate_new": rate_new, "rate_old": rate_old},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_s2_q2_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
