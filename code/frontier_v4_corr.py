# -*- coding: utf-8 -*-
"""量化 C2 与 O3c 的关系，并给出「折中最优」的几份稿子。"""
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import frontier_v4 as F   # 复用它的池（会打印表格，无所谓）

rows = F.rows


def r(x, y):
    mx, my = st.mean(x), st.mean(y)
    num = sum((a - mx) * (b - my) for a, b in zip(x, y))
    den = (sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y)) ** 0.5
    return num / den if den else float("nan")


c2 = [x["C2"] for x in rows]
o3c = [x["O3c"] for x in rows]
print()
print("池 n=%d  r(C2,O3c)=%+.3f  r(C2,O3)=%+.3f  r(O3c,O3)=%+.3f"
      % (len(rows), r(c2, o3c), r(c2, [x["O3"] for x in rows]), r(o3c, [x["O3"] for x in rows])))
best = sorted(rows, key=lambda x: -min(x["O3c"] / 55.9, x["C2"] / 128.1))[:5]
for b in best:
    print("  折中最优：O3c %.1f  C2 %.0f  C %.2f  Bc %.2f  ci %.1f  len %d"
          % (b["O3c"], b["C2"], b["C"], b["Bc"], b["ci"], b["len"]))
