# -*- coding: utf-8 -*-
"""`plans/392`：高 `edge_cv` 文档在 `Bc`/`S1` 上的代价（长度匹配确认批，零调用）。

用法：python -X utf8 code/qa_p3_tradeoff.py
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CACHE = ROOT / "results" / "qa_p3_docs.json"
FLOOR = 0.496
TOL = 40
PRIMARY = ["Bc", "S1"]
EXPLORE = ["C3", "O3c", "C", "ci"]


def pairs_for(rows):
    hi = [r for r in rows if r["ecv"] >= FLOOR]
    lo = [r for r in rows if r["ecv"] < FLOOR]
    out = []
    for scene in sorted({r["scene"] for r in hi}):
        cand = [r for r in lo if r["scene"] == scene]
        used = set()
        for h in sorted([r for r in hi if r["scene"] == scene], key=lambda r: r["len"]):
            best, bd = None, None
            for i, c in enumerate(cand):
                if id(c) in used:
                    continue
                d = abs(c["len"] - h["len"])
                if d <= TOL and (bd is None or d < bd):
                    best, bd = i, d
            if best is not None:
                used.add(id(cand[best]))
                out.append((h, cand[best], bd))
    return out


def rep(name, pairs, ax, expect):
    if not pairs:
        print("  %s：无配对" % ax)
        return None
    d = [h[ax] - l[ax] for h, l, _ in pairs]
    k = len(d)
    sd = st.stdev(d) if k > 1 else 0.0
    se = sd / k ** 0.5
    m = st.mean(d)
    z = m / se if se else 0.0
    ok = abs(z) > 2.24 and ((m > 0) if expect > 0 else (m < 0))
    print("  %-4s 高-低 = %+7.3f  SE %6.3f  z=%5.2f  %s" % (ax, m, se, z,
          "**确认**" if ok else ("显著但方向相反" if abs(z) > 2.24 else "未过阈值")))
    return z, m, ok


def main() -> int:
    rows = json.loads(CACHE.read_text(encoding="utf-8"))["rows"]
    print("缓存 %d 篇（高 %d）" % (len(rows), sum(1 for r in rows if r["ecv"] >= FLOOR)))

    P = pairs_for(rows)
    k = len(P)
    dmed = st.median([b for _, _, b in P]) if P else 0
    print("\n匹配对 %d；|Δlen| 中位 %.1f 字，最大 %d" % (k, dmed, max([b for _, _, b in P]) if P else 0))
    if k < 100 or dmed > 5:
        print("J3：**匹配失败，J1/J2 作废**")
    else:
        print("J3：匹配通过")
    print("\n=== 主要结局（α=0.025，|z|>2.24）===")
    r1 = rep("Bc", P, "Bc", +1)
    r2 = rep("S1", P, "S1", -1)
    print("\n=== 探索性（只报不判）===")
    for ax in EXPLORE:
        rep(ax, P, ax, 0)

    print("\n=== J4 场景 4 内单独重复 ===")
    P4 = [(h, l, b) for h, l, b in P if h["scene"] == 4]
    print("  场景4 对 %d" % len(P4))
    rep("Bc", P4, "Bc", +1)
    rep("S1", P4, "S1", -1)

    if r1 and r2:
        print("\nJ1 %s" % ("成立" if r1[2] else "未能证明"))
        print("J2 %s" % ("成立" if r2[2] else "未能证明"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
