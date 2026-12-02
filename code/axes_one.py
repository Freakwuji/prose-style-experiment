# -*- coding: utf-8 -*-
"""单文件 / 多文件的 13 轴对照：把实测值直接放进 L 带 P25–P75 里看。

用法：python code/axes_one.py results/samples_r47/s1n7.md [更多文件...]
只读。
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

from gate_axes import axes  # noqa: E402
from gate_calibration import author_windows  # noqa: E402

L = author_windows(120)


def q(v, f):
    v = sorted(v)
    k = (len(v) - 1) * f
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


BAND = {k: (q([w[k] for w in L], .25), q([w[k] for w in L], .75)) for k in L[0]}


def main() -> int:
    for arg in sys.argv[1:]:
        p = Path(arg)
        a = axes(p.read_text(encoding="utf-8"))
        if not a:
            print(f"{p.name}: 轴算不出来（段或句太少）")
            continue
        inside = sum(1 for k in BAND if BAND[k][0] <= a[k] <= BAND[k][1])
        print(f"\n=== {p.name}  在带内 {inside}/13 ===")
        for k, (lo, hi) in BAND.items():
            v = a[k]
            mark = "  " if lo <= v <= hi else ("↑" if v > hi else "↓")
            star = "" if lo <= v <= hi else f"  (带外 {mark})"
            print(f"  {k:20s} {v:9.2f}   带 [{lo:7.2f},{hi:7.2f}]{star}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
