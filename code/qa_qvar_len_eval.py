# -*- coding: utf-8 -*-
"""`plans/445`：第三题 × 剂量 2400 vs 原题 × 2400（零额外调用）。"""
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

ARMS = [("原题 1200", "a_p13_s4_base"), ("原题 2400", "a_lenK_s4_2400"),
        ("第三题 1200", "a_q3_s4_c"), ("第三题 2400", "a_q3_s4_2400")]


def stat(tag, scene=4):
    d = ROOT / "results" / "pool_n19" / tag
    rows = []
    for f in sorted(d.glob("s%dc*.md" % scene)):
        ft = BS.feat(f.read_text(encoding="utf-8-sig"))
        rows.append(ft)
    n = len(rows)
    lens = [r["len"] for r in rows]
    out = {"n": n, "med": st.median(lens), "sd": st.pstdev(lens),
           "mean": st.mean(lens),
           "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
           "clean": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0) / n,
           "strict": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0
                         and 39.13 <= r["O3c"] <= 78.26) / n}
    out["med_mde"] = 2.8 * 1.253 * out["sd"] / math.sqrt(n)
    return out


def main() -> int:
    res = {name: stat(tag) for name, tag in ARMS}
    print("%-12s %5s %8s %8s %8s %8s %8s" %
          ("臂", "n", "中位长度", "MDE", "长度门", "干净稿", "严格率"))
    for name, _ in ARMS:
        r = res[name]
        print("%-12s %5d %8.1f %8.1f %7.1f%% %7.1f%% %7.1f%%" %
              (name, r["n"], r["med"], r["med_mde"], 100 * r["gate"],
               100 * r["clean"], 100 * r["strict"]))

    def el(a, b):      # 弹性：剂量翻倍 ⇒ Δln/ln2
        return math.log(res[b]["med"] / res[a]["med"]) / math.log(2.0)

    e_old = el("原题 1200", "原题 2400")
    e_new = el("第三题 1200", "第三题 2400")
    d_new = res["第三题 2400"]["med"] - res["第三题 1200"]["med"]
    mde_new = 2.8 * math.sqrt((res["第三题 2400"]["med_mde"] / 2.8) ** 2
                              + (res["第三题 1200"]["med_mde"] / 2.8) ** 2)
    print("\n原题：1200→2400 中位 %.1f→%.1f（e=%.4f）"
          % (res["原题 1200"]["med"], res["原题 2400"]["med"], e_old))
    print("第三题：1200→2400 中位 %.1f→%.1f（Δ %+.1f，MDE %.1f，e=%.4f）"
          % (res["第三题 1200"]["med"], res["第三题 2400"]["med"], d_new, mde_new, e_new))

    m = res["第三题 2400"]["med"]
    print("\n—— 判据 ——")
    print("J1（第三题 2400 中位 ≥ 800）：%.1f ⇒ %s" % (m, "成立" if m >= 800 else "**未成立**"))
    print("J2（第三题 2400 中位 ≤ 780）：%.1f ⇒ %s" % (m, "成立" if m <= 780 else "**未成立**"))
    print("J3（e_第三题 > 2·e_原题 = %.4f）：%.4f ⇒ %s"
          % (2 * e_old, e_new, "成立" if e_new > 2 * e_old + 1e-9 else "**未成立**"))
    print("参考：A8 的 s4 判定线 600（长度门下限）")

    (ROOT / "results" / "qa_qvar_len_eval.json").write_text(
        json.dumps({"arms": res, "e_old": e_old, "e_new": e_new, "d_new": d_new},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_qvar_len_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
