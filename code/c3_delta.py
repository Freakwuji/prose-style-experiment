# -*- coding: utf-8 -*-
"""量化「修复抬高 C3」：成对比较 repair_bc2 的输入/输出目录（纯本地）。

`plans/146` §3 的一个批内观察（4.8→10.0）要变成可报的数：
  对每一对 (src, bc_sent*) 算 C3 的均匀性与"本无 C3 的稿子里被造出 C3"的比例。
"""
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cue_detect as C          # noqa: E402

PAIRS = [
    ("r66a", "bc_sent66a"),
    ("r66b", "bc_sent66b"),
    ("r66c", "bc_sent66c"),
    ("r60b", "bc_sent60b"),
    ("r64s4", "bc_sent64s4"),
    ("r64a_sub", "bc_sent64a_sub"),
    ("v5_51fam", "bc_sent51_3p"),
]


def c3(t: str) -> float:
    return float(((C.score(t) or {}).get("C3") or {}).get("rate", 0) or 0)


def main() -> int:
    print("%-12s %-14s %5s %10s %10s %10s %9s" % ("src", "修复后", "配对", "C3前中位", "C3后中位", "被造出C3", "均值Δ"))
    rows = []
    for src, out in PAIRS:
        a, b = ROOT / "results" / "pool_n19" / src, ROOT / "results" / "pool_n19" / out
        if not (a.exists() and b.exists()):
            continue
        pairs = [(p, b / p.name) for p in sorted(a.glob("*.md")) if (b / p.name).exists()]
        if not pairs:
            continue
        before = [c3(p.read_text(encoding="utf-8-sig")) for p, _ in pairs]
        after = [c3(q.read_text(encoding="utf-8-sig")) for _, q in pairs]
        zero_before = sum(1 for x in before if x == 0)
        made = sum(1 for x, y in zip(before, after) if x == 0 and y > 0) if zero_before else 0
        delta = st.mean([y - x for x, y in zip(before, after)])
        pct = "%.1f%%" % (100.0 * made / zero_before) if zero_before else "—"
        print("%-12s %-14s %5d %10.2f %10.2f %10s %+9.2f"
              % (src, out, len(pairs), st.median(before), st.median(after), pct, delta))
        # 条件统计：只在「原本就有 C3」的稿子里看放大倍数
        had = [(x, y) for x, y in zip(before, after) if x > 0]
        if had:
            mb = st.median([x for x, _ in had])
            ma = st.median([y for _, y in had])
            up = sum(1 for x, y in had if y > x)
            print("%-12s %-14s  └ 原有 C3>0 的 %3d 份：中位 %.1f → %.1f（放大 %.2f×），变大的 %d 份"
                  % ("", "", len(had), mb, ma, (ma / mb) if mb else float("nan"), up))
        rows.append((src, out, len(pairs), st.median(before), st.median(after), pct, delta))
    if rows:
        all_delta = st.mean([r[6] for r in rows])
        print("\n平均 ΔC3 = %+.2f（正数=修复在制造回声）" % all_delta)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
