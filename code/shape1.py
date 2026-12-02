# -*- coding: utf-8 -*-
"""单份样本的保形读数（n=1 版 1b）。

gate1b.py 要求每臂 n≥2（KS 两样本），单份样本只能看「值落在作者窗口分布的哪个百分位」。
判据同源：值落 P25–P75 = 形态在带内；KS 一栏对 n=1 不适用，标 n/a。

用法：python code/shape1.py results/samples_r86c/s3b.md
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

from gate_axes import axes                              # noqa: E402
from gate_calibration import author_windows             # noqa: E402


def pct(vals: list[float], v: float) -> float:
    return 100.0 * sum(1 for x in vals if x <= v) / len(vals)


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    L = author_windows(120)
    keys = [k for k in L[0]]
    for arg in sys.argv[1:]:
        p = Path(arg)
        a = axes(p.read_text(encoding="utf-8-sig"))
        if not a:
            print("读不出轴：", p)
            continue
        print(f"\n=== {p.name}  作者 L 窗口 n={len(L)}")
        print(f"{'轴':20s}{'我的值':>9s}{'百分位':>8s}{'P25–P75':>15s}  判定")
        ok = 0
        for k in keys:
            if k not in a:
                continue
            ys = [w[k] for w in L]
            s = sorted(ys)
            p25 = s[int(0.25 * (len(s) - 1))]
            p75 = s[int(0.75 * (len(s) - 1))]
            pc = pct(ys, a[k])
            inside = p25 <= a[k] <= p75
            ok += inside
            print(f"{k:20s}{a[k]:9.2f}{pc:7.1f}%[{p25:8.2f},{p75:8.2f}]  "
                  f"{'OK' if inside else '出带'}")
        print(f"形态在带 {ok}/{len(keys)} 轴（n=1 无 KS）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
