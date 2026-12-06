# -*- coding: utf-8 -*-
"""`plans/458`：s3 第二题 × {`state`, `conn1h`} × 1200（零额外调用）。"""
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
ARMS = [("原题 state（参照）", "a_p18_s3_base"),
        ("原题 conn1h 批1", "a_sk_conn1h_s23_1200"),
        ("原题 conn1h 批2", "a_sk_conn1h_s3_1200_rep"),
        ("新题 state", "a_q4_s3_c"),
        ("新题 conn1h", "a_q4_s3_ch")]


def stat(tag):
    d = ROOT / "results" / "pool_n19" / tag
    files = sorted(d.glob("s%dc*.md" % SC))
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in files]
    n = len(rows)
    lens = [r["len"] for r in rows]
    return {"n": n, "med_len": st.median(lens),
            "short": sum(1 for r in rows if r["len"] < 600) / n,
            "long": sum(1 for r in rows if r["len"] > 900) / n,
            "c3_flag": sum(1 for r in rows if r["C3"] != 0) / n,
            "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
            "clean": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0) / n,
            "strict": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0
                          and EDGE_LO <= r["O3c"] <= EDGE_HI) / n,
            "o3c_low": sum(1 for r in rows if r["O3c"] < EDGE_LO and 600 <= r["len"] <= 900
                           and r["C3"] == 0) / n,
            "o3c_high": sum(1 for r in rows if r["O3c"] > EDGE_HI and 600 <= r["len"] <= 900
                            and r["C3"] == 0) / n,
            "O3c_med": st.median([r["O3c"] for r in rows])}


def main() -> int:
    res = {k: stat(t) for k, t in ARMS}
    print("%-20s %4s %8s %8s %8s %8s %8s %8s %8s" %
          ("臂", "n", "中位长度", "偏短", "C3命中", "长度门", "干净稿", "严格率", "O3c中位"))
    for k, _ in ARMS:
        r = res[k]
        print("%-20s %4d %8.1f %7.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%% %8.2f" %
              (k, r["n"], r["med_len"], 100 * r["short"], 100 * r["c3_flag"],
               100 * r["gate"], 100 * r["clean"], 100 * r["strict"], r["O3c_med"]))

    b, c = res["新题 state"], res["新题 conn1h"]
    print("\n—— 新题面上 conn1h 的作用 ——")
    print("中位长度 %.1f → %.1f（Δ %+.1f）" % (b["med_len"], c["med_len"], c["med_len"] - b["med_len"]))
    for key, label in (("c3_flag", "C3 命中率"), ("gate", "长度门"), ("clean", "干净稿"),
                       ("strict", "严格率")):
        d = c[key] - b[key]
        mde = 2.8 * math.sqrt(b[key] * (1 - b[key]) / b["n"] + c[key] * (1 - c[key]) / c["n"])
        print("%-10s %.1f%% → %.1f%%（Δ %+.1fpp，MDE %.1fpp，z %.2f）"
              % (label, 100 * b[key], 100 * c[key], 100 * d, 100 * mde, abs(d) / mde if mde else 0))
    d_c3 = 100 * (c["c3_flag"] - b["c3_flag"])
    rate = (c["med_len"] - b["med_len"]) / d_c3 if d_c3 else float("nan")
    print("新题字/pp = %.2f（原题 3.72）" % rate)

    print("\n—— 判据 ——")
    print("J1（C3 ≤ 新题 state − 10pp = %.1f%%）：%.1f%% ⇒ %s"
          % (100 * b["c3_flag"] - 10, 100 * c["c3_flag"],
             "成立" if c["c3_flag"] <= b["c3_flag"] - 0.10 else "**未能证明**"))
    print("J2（新题 conn1h 严格率 ≥ 新题 state）：%.1f%% vs %.1f%% ⇒ %s"
          % (100 * c["strict"], 100 * b["strict"],
             "成立" if c["strict"] >= b["strict"] else "**未能证明**"))
    print("J3（新题 conn1h 严格率 ≥ 20.0%%）：%.1f%% ⇒ %s"
          % (100 * c["strict"], "成立" if c["strict"] >= 0.20 else "**未能证明**"))
    print("J4（新题字/pp ≤ 5.0）：%.2f ⇒ %s"
          % (rate, "成立" if rate <= 5.0 else "**未能证明**"))
    j5 = all(EDGE_LO <= res[k]["O3c_med"] <= EDGE_HI for k in ("新题 state", "新题 conn1h"))
    print("J5（两臂 O3c 中位带内）：%.2f / %.2f ⇒ %s"
          % (b["O3c_med"], c["O3c_med"], "成立" if j5 else "**未成立**"))

    (ROOT / "results" / "qa_s3_q2_eval.json").write_text(
        json.dumps({"arms": res, "rate": rate}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_s3_q2_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
