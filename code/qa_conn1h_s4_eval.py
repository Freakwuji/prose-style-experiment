# -*- coding: utf-8 -*-
"""`plans/452`：`conn1h` 从 s1 搬到 s4（零额外调用）。"""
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
ARMS = [("s4 第三题 1200 state", "a_q3_s4_c"), ("s4 第三题 1200 conn1h", "a_sk_conn1h_s4_1200"),
        ("s4 第三题 2400 state", "a_q3_s4_2400"), ("s4 原题 1200 state", "a_p13_s4_base")]


def stat(tag, scene=4):
    d = ROOT / "results" / "pool_n19" / tag
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % scene))]
    n = len(rows)
    lens = [r["len"] for r in rows]
    out = {"n": n, "med_len": st.median(lens), "sd_len": st.pstdev(lens),
           "c3_flag": sum(1 for r in rows if r["C3"] != 0) / n,
           "short": sum(1 for r in rows if r["len"] < 600) / n,
           "long": sum(1 for r in rows if r["len"] > 900) / n,
           "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
           "clean": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0) / n,
           "strict": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0
                         and EDGE_LO <= r["O3c"] <= EDGE_HI) / n,
           "O3c_med": st.median([r["O3c"] for r in rows]),
           "S1_mean": st.mean([r["S1"] for r in rows])}
    return out


def main() -> int:
    res = {k: stat(t) for k, t in ARMS}
    print("%-26s %5s %8s %8s %8s %8s %8s %8s %8s %8s" %
          ("臂", "n", "中位长度", "偏短", "偏长", "C3命中", "长度门", "干净稿", "严格率", "O3c中位"))
    for k, _ in ARMS:
        r = res[k]
        print("%-26s %5d %8.1f %7.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%% %8.2f" %
              (k, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"],
               100 * r["c3_flag"], 100 * r["gate"], 100 * r["clean"], 100 * r["strict"],
               r["O3c_med"]))

    a, b = res["s4 第三题 1200 state"], res["s4 第三题 1200 conn1h"]
    print("\n—— conn1h 在 s4 的作用（同题同剂量）——")
    print("中位长度 %.1f → %.1f（Δ %+.1f）" % (a["med_len"], b["med_len"], b["med_len"] - a["med_len"]))
    for key, label in (("c3_flag", "C3 命中率"), ("gate", "长度门"), ("clean", "干净稿"),
                       ("strict", "严格率")):
        d = b[key] - a[key]
        mde = 2.8 * math.sqrt(a[key] * (1 - a[key]) / a["n"] + b[key] * (1 - b[key]) / b["n"])
        print("%-10s %.1f%% → %.1f%%（Δ %+.1fpp，MDE %.1fpp，z %.2f）"
              % (label, 100 * a[key], 100 * b[key], 100 * d, 100 * mde, abs(d) / mde if mde else 0))

    print("\n—— 判据 ——")
    print("J1（C3 命中率 ≤ 45.9%%）：%.1f%% ⇒ %s"
          % (100 * b["c3_flag"], "成立" if b["c3_flag"] <= 0.459 else "**未能证明**"))
    print("J2（严格率 ≥ 25%%）：%.1f%% ⇒ %s"
          % (100 * b["strict"], "成立" if b["strict"] >= 0.25 else "**未能证明**"))
    print("J3（长度门 ≥ 55%%）：%.1f%% ⇒ %s"
          % (100 * b["gate"], "成立" if b["gate"] >= 0.55 else "**未成立**"))
    print("J4（中位长度 600–900）：%.1f ⇒ %s"
          % (b["med_len"], "成立" if 600 <= b["med_len"] <= 900 else "**未成立**"))
    print("J5（O3c 中位带内）：%.2f ⇒ %s"
          % (b["O3c_med"], "成立" if EDGE_LO <= b["O3c_med"] <= EDGE_HI else "**未成立**"))

    (ROOT / "results" / "qa_conn1h_s4_eval.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_conn1h_s4_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
