# -*- coding: utf-8 -*-
"""`plans/464`：句数（计数）指令 × 骨架，s3 新题 @1200（零额外调用）。"""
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
ARMS = [("conn1h 25-30句（基）", "a_q4_s3_ch"), ("conn1h 40-45句", "a_q4_s3_ch_s40"),
        ("state 25-30句（基）", "a_q4_s3_c"), ("state 40-45句", "a_q4_s3_c_s40")]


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


def mde_prop(a, b, key):
    return 2.8 * math.sqrt(a[key] * (1 - a[key]) / a["n"] + b[key] * (1 - b[key]) / b["n"])


def mde_med(a, b):
    return 2.8 * math.sqrt((1.253 * a["sd_len"]) ** 2 / a["n"] + (1.253 * b["sd_len"]) ** 2 / b["n"])


def main() -> int:
    res = {k: stat(t) for k, t in ARMS}
    print("%-22s %4s %8s %7s %7s %8s %8s %8s %8s %8s" %
          ("臂", "n", "中位长度", "偏短", "偏长", "C3命中", "长度门", "干净稿", "严格率", "O3c中位"))
    for k, _ in ARMS:
        r = res[k]
        print("%-22s %4d %8.1f %6.1f%% %6.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%% %8.2f" %
              (k, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"], 100 * r["c3_flag"],
               100 * r["gate"], 100 * r["clean"], 100 * r["strict"], r["O3c_med"]))

    print("\n—— 句数指令的效果（40-45 句 − 25-30 句）——")
    for sk in ("conn1h", "state"):
        a, b = res["%s 25-30句（基）" % sk], res["%s 40-45句" % sk]
        d = b["med_len"] - a["med_len"]
        mde = mde_med(a, b)
        print("%-7s 中位 %6.1f → %6.1f（Δ %+7.1f，MDE %6.1f，z %.2f）"
              % (sk, a["med_len"], b["med_len"], d, mde, abs(d) / mde if mde else 0))
        for key, label in (("short", "偏短"), ("long", "偏长"), ("c3_flag", "C3"),
                           ("gate", "长度门"), ("clean", "干净稿"), ("strict", "严格率")):
            dd = b[key] - a[key]
            m = mde_prop(a, b, key)
            print("        %-6s %5.1f%% → %5.1f%%（Δ %+6.1fpp，MDE %5.1fpp，z %+.2f）"
                  % (label, 100 * a[key], 100 * b[key], 100 * dd, 100 * m, dd / m if m else 0))

    ch = res["conn1h 40-45句"]
    st_ = res["state 40-45句"]
    ch0 = res["conn1h 25-30句（基）"]
    st0 = res["state 25-30句（基）"]
    print("\n—— 判据 ——")
    print("J1（conn1h 中位 ≥ 700）：%.1f ⇒ %s" % (ch["med_len"], "成立" if ch["med_len"] >= 700 else "**未成立**"))
    print("J2（conn1h 偏短 ≤ 20%%）：%.1f%% ⇒ %s" % (100 * ch["short"], "成立" if ch["short"] <= 0.20 else "**未成立**"))
    print("J3（conn1h C3 ≤ 35%%）：%.1f%% ⇒ %s" % (100 * ch["c3_flag"], "成立" if ch["c3_flag"] <= 0.35 else "**未能证明**"))
    print("J4（conn1h 严格率 ≥ 35%%）：%.1f%% ⇒ %s" % (100 * ch["strict"], "成立" if ch["strict"] >= 0.35 else "**未能证明**"))
    print("J5（conn1h 偏长 ≤ 15%%）：%.1f%% ⇒ %s" % (100 * ch["long"], "成立" if ch["long"] <= 0.15 else "**未成立**"))
    print("J6（state 中位 ≥ 780）：%.1f ⇒ %s" % (st_["med_len"], "成立" if st_["med_len"] >= 780 else "**未成立**"))
    print("J7（state 偏长 ≤ 25%%）：%.1f%% ⇒ %s" % (100 * st_["long"], "成立" if st_["long"] <= 0.25 else "**未成立**"))

    d1 = ch["clean"] - ch0["clean"]
    d2 = ch["strict"] - ch0["strict"]
    print("\n附：conn1h 40-45 句相对基线 干净稿 %+.1fpp、严格率 %+.1fpp（MDE %.1f / %.1f）"
          % (100 * d1, 100 * d2, 100 * mde_prop(ch0, ch, "clean"), 100 * mde_prop(ch0, ch, "strict")))

    (ROOT / "results" / "qa_sentcount_s40_eval.json").write_text(
        json.dumps({"arms": res}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_sentcount_s40_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
