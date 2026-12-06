# -*- coding: utf-8 -*-
"""`plans/450`：骨架机制旋钮（plain / conn1h）对 `C3` 的作用。零额外调用。"""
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
ARMS = [("state 2400（对照）", "a_q2_s1_c_2400"), ("plain 2400", "a_sk_plain_s1_2400"),
        ("conn1h 2400", "a_sk_conn1h_s1_2400"), ("conn1h 3600", "a_sk_conn1h_s1_3600")]


def stat(tag, scene=1):
    d = ROOT / "results" / "pool_n19" / tag
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % scene))]
    n = len(rows)
    lens = [r["len"] for r in rows]
    out = {"n": n, "med_len": st.median(lens),
           "c3_flag": sum(1 for r in rows if r["C3"] != 0) / n,
           "C3_mean": st.mean([r["C3"] for r in rows]),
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
    print("%-24s %5s %8s %8s %8s %8s %8s %8s %8s %8s" %
          ("臂", "n", "中位长度", "偏短", "偏长", "C3命中", "C3均值", "长度门", "干净稿", "严格率"))
    for k, _ in ARMS:
        r = res[k]
        print("%-24s %5d %8.1f %7.1f%% %7.1f%% %7.1f%% %8.2f %7.1f%% %7.1f%% %7.1f%%" %
              (k, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"],
               100 * r["c3_flag"], r["C3_mean"], 100 * r["gate"], 100 * r["clean"],
               100 * r["strict"]))
    print("%-24s %5s %8s %8s %8s" % ("", "", "O3c中位", "S1均值", ""))
    for k, _ in ARMS:
        print("%-24s %5s %8.2f %8.2f" % (k, "", res[k]["O3c_med"], res[k]["S1_mean"]))

    base = res["state 2400（对照）"]
    print("\n—— 与 state 比（`C3` 命中率）——")
    hits = []
    for k, _ in ARMS[1:]:
        b = res[k]
        d = b["c3_flag"] - base["c3_flag"]
        mde = 2.8 * math.sqrt(b["c3_flag"] * (1 - b["c3_flag"]) / b["n"]
                              + base["c3_flag"] * (1 - base["c3_flag"]) / base["n"])
        hits.append((k, d, mde))
        print("%-24s %.1f%% vs %.1f%%（Δ %+.1fpp，MDE %.1fpp，z %.2f）"
              % (k, 100 * b["c3_flag"], 100 * base["c3_flag"], 100 * d, 100 * mde,
                 abs(d) / mde if mde else 0))

    print("\n—— 判据 ——")
    j1 = any(b["c3_flag"] <= 0.484 for k, _ in ARMS[1:] for b in [res[k]])
    print("J1（至少一臂 C3 命中率 ≤ 48.4%%）：%s ⇒ %s"
          % (" / ".join("%s %.1f%%" % (k, 100 * res[k]["c3_flag"]) for k, _ in ARMS[1:]),
             "成立" if j1 else "**未能证明**"))
    j2 = res["plain 2400"]["c3_flag"] < base["c3_flag"]
    print("J2（plain 的 C3 低于 state）：%.1f%% vs %.1f%% ⇒ %s"
          % (100 * res["plain 2400"]["c3_flag"], 100 * base["c3_flag"],
             "成立" if j2 else "**未能证明**"))
    best = max((k for k, _ in ARMS[1:]), key=lambda k: res[k]["strict"])
    print("J3（最好严格率 ≥ 20%%）：%s 的 %.1f%% ⇒ %s"
          % (best, 100 * res[best]["strict"], "成立" if res[best]["strict"] >= 0.20 else "**未能证明**"))
    j4 = all(EDGE_LO <= res[k]["O3c_med"] <= EDGE_HI for k, _ in ARMS[1:])
    print("J4（两臂 O3c 中位带内）：%s ⇒ %s"
          % (" / ".join("%s %.2f" % (k, res[k]["O3c_med"]) for k, _ in ARMS[1:]),
             "成立" if j4 else "**未成立**"))
    j5 = all(res[k]["med_len"] >= 600 for k, _ in ARMS[1:])
    print("J5（两臂中位 ≥ 600）：%s ⇒ %s"
          % (" / ".join("%s %.1f" % (k, res[k]["med_len"]) for k, _ in ARMS[1:]),
             "成立" if j5 else "**未成立**"))

    # ---- `plans/451`：conn1h 剂量 2400 → 3600 ----
    a, b = res["conn1h 2400"], res["conn1h 3600"]
    d_len = b["med_len"] - a["med_len"]
    mde_len = 2.8 * math.sqrt(1.253 ** 2 * (a.get("sd_len", 0.0) ** 2 + b.get("sd_len", 0.0) ** 2) / a["n"]) \
        if a.get("sd_len") else float("nan")
    print("\n—— `451`：conn1h 剂量 2400 → 3600 ——")
    print("中位长度 %.1f → %.1f（Δ %+.1f）" % (a["med_len"], b["med_len"], d_len))
    print("剂量弹性 e = ln(%.1f/%.1f)/ln(3600/2400) = %.4f"
          % (b["med_len"], a["med_len"],
             math.log(b["med_len"] / a["med_len"]) / math.log(1.5)))
    for key, label in (("c3_flag", "C3 命中率"), ("gate", "长度门"), ("clean", "干净稿"),
                       ("strict", "严格率")):
        d = b[key] - a[key]
        mde = 2.8 * math.sqrt(a[key] * (1 - a[key]) / a["n"] + b[key] * (1 - b[key]) / b["n"])
        print("%-10s %.1f%% → %.1f%%（Δ %+.1fpp，MDE %.1fpp，z %.2f）"
              % (label, 100 * a[key], 100 * b[key], 100 * d, 100 * mde,
                 abs(d) / mde if mde else 0))
    print("`451` 判据：J1 中位 ≥ 620 ⇒ %.1f %s；J2 C3 ≤ 48.4%% ⇒ %.1f%% %s；"
          "J3 严格率 ≥ 20%% ⇒ %.1f%% %s；J4 O3c 带内 ⇒ %.2f %s"
          % (b["med_len"], "成立" if b["med_len"] >= 620 else "**未成立**",
             100 * b["c3_flag"], "成立" if b["c3_flag"] <= 0.484 else "**未能证明**",
             100 * b["strict"], "成立" if b["strict"] >= 0.20 else "**未能证明**",
             b["O3c_med"], "成立" if EDGE_LO <= b["O3c_med"] <= EDGE_HI else "**未成立**"))

    (ROOT / "results" / "qa_skel_c3_eval.json").write_text(
        json.dumps({"arms": res, "hits": hits}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_skel_c3_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
