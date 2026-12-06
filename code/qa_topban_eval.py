# -*- coding: utf-8 -*-
"""`plans/476`：加强式顶针禁令能否把 `C3` 压到 30% 以下（零额外调用）。"""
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
K_BASE, K_TK, K_TKN, K_NOC = "对照EIGHT", "禁令+EIGHT", "禁令+7条", "7条无禁令"
ARMS = [(K_BASE, "a_q5_s3_cg36"),
        (K_TK, "a_q5_s3_cg36_tk"),
        (K_TKN, "a_q5_s3_cg36_tk_noc"),
        (K_NOC, "a_q5_s3_cg36_noc")]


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
    print("%-12s %4s %7s %7s %7s %8s %8s %8s %8s %8s %8s" %
          ("臂", "n", "中位", "偏短", "偏长", "C3命中", "C3均值", "长度门", "干净稿", "严格率", "内带率"))
    for k, _ in ARMS:
        r = res[k]
        print("%-12s %4d %7.1f %6.1f%% %6.1f%% %7.1f%% %8.2f %7.1f%% %7.1f%% %7.1f%% %7.1f%%" %
              (k, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"], 100 * r["c3_flag"],
               r["c3_sum"], 100 * r["gate"], 100 * r["clean"], 100 * r["strict"],
               100 * r["clean_share"]))
    for k, _ in ARMS:
        print("   %-10s O3c中位 %6.2f" % (k, res[k]["O3c_med"]))

    print("\n—— 因果对比（加禁令 − 不加） ——")
    for ka, kb, label in ((K_TK, K_BASE, "含矛盾"), (K_TKN, K_NOC, "无矛盾")):
        a, b = res[ka], res[kb]
        for key, name in (("c3_flag", "C3"), ("clean", "干净稿"), ("strict", "严格率"),
                          ("gate", "长度门"), ("long", "偏长")):
            d = a[key] - b[key]
            m = mde_prop(a, b, key)
            print("%-8s %-6s %5.1f%% → %5.1f%%（Δ %+6.1fpp，MDE %5.1fpp，z %+.2f）"
                  % (label, name, 100 * b[key], 100 * a[key], 100 * d, 100 * m, d / m if m else 0))
        print("中位 %.1f → %.1f（Δ %+.1f）" % (b["med_len"], a["med_len"], a["med_len"] - b["med_len"]))

    tk, tkn = res[K_TK], res[K_TKN]
    print("\n—— 判据 ——")
    print("J1（禁令+7条 C3 ≤ 28%%）：%.1f%% ⇒ %s"
          % (100 * tkn["c3_flag"], "成立" if tkn["c3_flag"] <= 0.28 else "**未能证明**"))
    print("J2（禁令+EIGHT C3 ≤ 32%%）：%.1f%% ⇒ %s"
          % (100 * tk["c3_flag"], "成立" if tk["c3_flag"] <= 0.32 else "**未能证明**"))
    print("J3（至少一臂干净稿 ≥ 55%%）：%.1f%% / %.1f%% ⇒ %s"
          % (100 * tk["clean"], 100 * tkn["clean"],
             "成立" if max(tk["clean"], tkn["clean"]) >= 0.55 else "**未能证明**"))
    print("J4（至少一臂严格率 ≥ 42%%）：%.1f%% / %.1f%% ⇒ %s"
          % (100 * tk["strict"], 100 * tkn["strict"],
             "成立" if max(tk["strict"], tkn["strict"]) >= 0.42 else "**未能证明**"))
    ok5 = all(660 <= res[k]["med_len"] <= 760 for k in (K_TK, K_TKN))
    print("J5（两臂中位 660–760）：%.1f / %.1f ⇒ %s"
          % (tk["med_len"], tkn["med_len"], "成立" if ok5 else "**未成立**"))
    d6 = tk["c3_flag"] - tkn["c3_flag"]
    print("J6（两臂 C3 差 ≥ 8pp）：%+.1fpp ⇒ %s"
          % (100 * d6, "成立（矛盾有影响）" if abs(d6) >= 0.08 else "矛盾被自行消解"))

    (ROOT / "results" / "qa_topban_eval.json").write_text(
        json.dumps({"arms": res}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_topban_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
