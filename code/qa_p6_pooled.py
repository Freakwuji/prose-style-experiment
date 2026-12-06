# -*- coding: utf-8 -*-
"""P6：用池内合并样本重做 2×2（骨架 × 配方）（`plans/376` 执行脚本，零调用）

场景 1；骨架 state/chain × 配方 含dense/去dense。
位置统计量：中位数（主，SE=1.253σ/√n）与均值（对照）。
判据：|ΔΔ| > MDE(=2.8·SE(ΔΔ)) 且 > 1.96·SE(ΔΔ) ⇒ 存在交互。

用法：python -X utf8 code/qa_p6_pooled.py
"""
from __future__ import annotations

import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

LO, HI = 39.13, 78.26
AXES = ["S1", "O3c", "C3"]


def cells():
    j = json.loads((ROOT / "results" / "qa_arm_features.json").read_text(encoding="utf-8"))
    F = j["fields"]
    out = {}
    for t, v in j["arms"].items():
        m = v["meta"]
        sk, sc, fl = m.get("skel"), m.get("scene_file"), m.get("fill")
        if sc != 1 or not isinstance(fl, str) or sk not in ("state", "chain"):
            continue
        rec = "含dense" if "dense" in fl.split(",") else "去dense"
        out.setdefault((sk, rec), []).extend(dict(zip(F, r)) for r in v["rows"])
    return out


def med_se(xs):
    return 1.253 * st.stdev(xs) / (len(xs) ** 0.5)


def main() -> int:
    C = cells()
    print("=== 2×2 四格（场景1）===")
    for k in sorted(C):
        xs = [d["S1"] for d in C[k]]
        print("  %-6s × %-6s n=%-5d S1 中位=%6.2f 均=%6.2f" % (k[0], k[1], len(xs), st.median(xs), st.mean(xs)))
    missing = [k for k in (("state", "含dense"), ("state", "去dense"), ("chain", "含dense"), ("chain", "去dense")) if k not in C]
    if missing:
        print("缺格：", missing)
        return 1

    for ax in AXES:
        print("\n=== %s ===" % ax)
        med, se = {}, {}
        for k, rows in C.items():
            xs = [d[ax] for d in rows]
            med[k], se[k] = st.median(xs), med_se(xs)
        s_d = med[("state", "含dense")]
        s_n = med[("state", "去dense")]
        c_d = med[("chain", "含dense")]
        c_n = med[("chain", "去dense")]
        dd = (c_d - s_d) - (c_n - s_n)
        sedd = math.sqrt(se[("state", "含dense")] ** 2 + se[("state", "去dense")] ** 2
                         + se[("chain", "含dense")] ** 2 + se[("chain", "去dense")] ** 2)
        mde = 2.8 * sedd
        z = abs(dd) / mde if mde else 0.0
        print("  骨架效应@含dense: %+8.2f   骨架效应@去dense: %+8.2f" % (c_d - s_d, c_n - s_n))
        print("  配方效应@state:   %+8.2f   配方效应@chain:   %+8.2f" % (s_n - s_d, c_n - c_d))
        print("  ΔΔ = %+8.2f   SE %.2f   MDE %.2f   z=%.2f  ⇒ %s"
              % (dd, sedd, mde, z,
                 ("存在交互" if (abs(dd) > mde and abs(dd) > 1.96 * sedd) else "未能证明有交互")))

    print("\n=== 三端点成品率（逐篇 vs 带，不受位置统计量影响）===")
    print("%-6s %-6s %6s %8s %8s %8s" % ("骨架", "配方", "n", "长度门%", "干净稿%", "严格%"))
    for k in sorted(C):
        rows = C[k]
        n = len(rows)
        g = sum(1 for d in rows if 600 <= d["len"] <= 900)
        c = sum(1 for d in rows if 600 <= d["len"] <= 900 and d["C3"] == 0)
        s = sum(1 for d in rows if 600 <= d["len"] <= 900 and d["C3"] == 0 and LO <= d["O3c"] <= HI)
        print("%-6s %-6s %6d %8.1f %8.1f %8.1f" % (k[0], k[1], n, 100 * g / n, 100 * c / n, 100 * s / n))

    out = ROOT / "results" / "qa_p6_pooled.json"
    out.write_text(json.dumps({"%s|%s" % k: dict(n=len(v),
                                                s1_med=st.median([d["S1"] for d in v]),
                                                s1_mean=st.mean([d["S1"] for d in v]))
                               for k, v in C.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % out.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
