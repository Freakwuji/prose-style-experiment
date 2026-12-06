# -*- coding: utf-8 -*-
"""`plans/447`：s1 两杠杆叠加（题面 × 剂量）对照。零额外调用。"""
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
import qa_compare as Q         # noqa: E402

EDGE = 39.13
ARMS = [("原题 1200", "a_p12_v1"), ("原题 1800", "a_lenB_1800"),
        ("新题 1200", "a_q2_s1_c"), ("新题 2400", "a_q2_s1_c_2400")]


def stat(tag, scene=1):
    d = ROOT / "results" / "pool_n19" / tag
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % scene))]
    n = len(rows)
    lens = [r["len"] for r in rows]
    o3 = [r["O3c"] for r in rows]
    out = {"n": n, "med_len": st.median(lens), "sd_len": st.pstdev(lens),
           "O3c_med": st.median(o3), "O3c_mean": st.mean(o3),
           "below": sum(1 for v in o3 if v < EDGE) / n,
           "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
           "clean": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0) / n,
           "strict": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0
                         and EDGE <= r["O3c"] <= 78.26) / n}
    out["med_mde"] = 2.8 * 1.253 * out["sd_len"] / math.sqrt(n)
    return out


def main() -> int:
    res = {k: stat(t) for k, t in ARMS}
    print("%-10s %5s %8s %8s %8s %8s %9s %8s %8s" %
          ("臂", "n", "中位长度", "长度门", "干净稿", "严格率", "O3c中位", "低于下沿", "MDE中位"))
    for k, _ in ARMS:
        r = res[k]
        print("%-10s %5d %8.1f %7.1f%% %7.1f%% %7.1f%% %9.2f %7.1f%% %8.1f" %
              (k, r["n"], r["med_len"], 100 * r["gate"], 100 * r["clean"],
               100 * r["strict"], r["O3c_med"], 100 * r["below"], r["med_mde"]))

    a, b = res["新题 1200"], res["新题 2400"]
    d_len = b["med_len"] - a["med_len"]
    mde_len = 2.8 * math.sqrt((a["med_mde"] / 2.8) ** 2 + (b["med_mde"] / 2.8) ** 2)
    d_strict = b["strict"] - a["strict"]
    mde_strict = 2.8 * math.sqrt(a["strict"] * (1 - a["strict"]) / a["n"]
                                 + b["strict"] * (1 - b["strict"]) / b["n"])
    print("\n新题 1200→2400：中位长度 %+.1f（MDE %.1f，z %.2f）；严格率 %+.1fpp（MDE %.1fpp，z %.2f）"
          % (d_len, mde_len, d_len / mde_len, 100 * d_strict, 100 * mde_strict,
             abs(d_strict) / mde_strict if mde_strict else 0))
    print("新题 2400 vs 原题 1200：严格率 %.1f%% vs %.1f%%（Δ %+.1fpp）"
          % (100 * b["strict"], 100 * res["原题 1200"]["strict"],
             100 * (b["strict"] - res["原题 1200"]["strict"])))

    print("\n—— 判据 ——")
    print("J1（新题 2400 中位 ≥ 620）：%.1f ⇒ %s"
          % (b["med_len"], "成立" if b["med_len"] >= 620 else "**未成立**"))
    print("J2（新题 2400 严格率 ≥ 15%%）：%.1f%% ⇒ %s"
          % (100 * b["strict"], "成立" if b["strict"] >= 0.15 else "**未能证明**"))
    print("J3（新题 2400 的 O3c 中位 ≥ 39.13）：%.2f ⇒ %s"
          % (b["O3c_med"], "成立" if b["O3c_med"] >= EDGE else "**未成立**"))
    print("J4（新题 2400 长度门 ≥ 40%%）：%.1f%% ⇒ %s"
          % (100 * b["gate"], "成立" if b["gate"] >= 0.40 else "**未成立**"))

    (ROOT / "results" / "qa_two_levers_eval.json").write_text(
        json.dumps({"arms": res, "d_len": d_len, "mde_len": mde_len,
                    "d_strict": d_strict, "mde_strict": mde_strict},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_two_levers_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
