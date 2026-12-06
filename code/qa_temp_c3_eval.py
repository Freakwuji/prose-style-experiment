# -*- coding: utf-8 -*-
"""`plans/449`：温度三点（0.6 / 0.85 / 1.1）对 `C3` 与成品率的作用。零额外调用。"""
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
POINTS = [(0.6, "a_t06_s1_2400"), (0.85, "a_q2_s1_c_2400"), (1.1, "a_t11_s1_2400")]


def stat(tag, scene=1):
    d = ROOT / "results" / "pool_n19" / tag
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % scene))]
    n = len(rows)
    lens = [r["len"] for r in rows]
    o3 = [r["O3c"] for r in rows]
    out = {"n": n, "med_len": st.median(lens),
           "c3_flag": sum(1 for r in rows if r["C3"] != 0) / n,
           "C3_mean": st.mean([r["C3"] for r in rows]),
           "short": sum(1 for r in rows if r["len"] < 600) / n,
           "long": sum(1 for r in rows if r["len"] > 900) / n,
           "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
           "clean": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0) / n,
           "strict": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0
                         and EDGE_LO <= r["O3c"] <= EDGE_HI) / n,
           "O3c_med": st.median(o3)}
    return out


def main() -> int:
    res = {("%.2f" % t): stat(tag) for t, tag in POINTS}
    print("%-6s %5s %8s %8s %8s %8s %8s %8s %8s %8s" %
          ("TEMP", "n", "中位长度", "偏短", "偏长", "C3命中", "C3均值", "长度门", "干净稿", "严格率"))
    for t, _ in POINTS:
        r = res["%.2f" % t]
        print("%-6.2f %5d %8.1f %7.1f%% %7.1f%% %7.1f%% %8.2f %7.1f%% %7.1f%% %7.1f%%" %
              (t, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"],
               100 * r["c3_flag"], r["C3_mean"], 100 * r["gate"], 100 * r["clean"],
               100 * r["strict"]))

    base = res["0.85"]
    print("\n—— 与 0.85 逐点比（C3 命中率）——")
    hits = []
    for t, _ in POINTS:
        if t == 0.85:
            continue
        b = res["%.2f" % t]
        d = b["c3_flag"] - base["c3_flag"]
        mde = 2.8 * math.sqrt(b["c3_flag"] * (1 - b["c3_flag"]) / b["n"]
                              + base["c3_flag"] * (1 - base["c3_flag"]) / base["n"])
        hits.append((t, d, mde))
        print("TEMP %.2f：%.1f%% vs %.1f%%（Δ %+.1fpp，MDE %.1fpp，z %.2f）"
              % (t, 100 * b["c3_flag"], 100 * base["c3_flag"], 100 * d, 100 * mde,
                 abs(d) / mde if mde else 0))

    seq = [res["%.2f" % t]["c3_flag"] for t, _ in POINTS]
    mono_inc = seq[0] <= seq[1] <= seq[2]
    mono_dec = seq[0] >= seq[1] >= seq[2]
    print("\n三点 C3 命中率：%.1f%% / %.1f%% / %.1f%% ⇒ %s"
          % (100 * seq[0], 100 * seq[1], 100 * seq[2],
             "单调递增" if mono_inc else ("单调递减" if mono_dec else "**非单调**")))

    print("\n—— 判据 ——")
    j1 = any(abs(d) >= mde for _, d, mde in hits)
    print("J1（至少一点 |Δ| ≥ 该点 MDE）：%s ⇒ %s"
          % (" / ".join("%.1fpp vs MDE %.1f" % (100 * d, 100 * m) for _, d, m in hits),
             "成立" if j1 else "**未能证明**"))
    print("J2（三点单调）：%s ⇒ %s"
          % ("单调" if (mono_inc or mono_dec) else "非单调",
             "成立（可报方向）" if (mono_inc or mono_dec) else "**未能证明方向**"))
    best = max(("0.60", "0.85", "1.10"), key=lambda k: res[k]["strict"])
    print("J3（最好温度严格率 ≥ 20%%）：最好 %.2f 的 %.1f%% ⇒ %s"
          % (float(best), 100 * res[best]["strict"],
             "成立" if res[best]["strict"] >= 0.20 else "**未能证明**"))
    j4 = all(res["%.2f" % t]["med_len"] >= 600 for t, _ in POINTS if t != 0.85)
    print("J4（两个新臂中位 ≥ 600）：0.60 %.1f / 1.10 %.1f ⇒ %s"
          % (res["0.60"]["med_len"], res["1.10"]["med_len"], "成立" if j4 else "**未成立**"))

    (ROOT / "results" / "qa_temp_c3_eval.json").write_text(
        json.dumps({"points": res, "hits": hits, "seq": seq,
                    "mono_inc": mono_inc, "mono_dec": mono_dec},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_temp_c3_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
