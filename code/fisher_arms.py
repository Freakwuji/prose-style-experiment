# -*- coding: utf-8 -*-
"""两臂达标率的 Fisher 精确检验（单侧：新臂是否优于基线臂）。

用法：python code/fisher_arms.py 2 3 0 12      # 新臂 2/3，基线 0/12
只读，不写盘。p 自己算，不手填。
"""
from __future__ import annotations

import math
import sys


def main() -> int:
    if len(sys.argv) != 5:
        print(__doc__)
        return 1
    a1, s1, a2, s2 = (int(x) for x in sys.argv[1:])   # 新臂 a1/s1，基线 a2/s2
    N, K = s1 + s2, a1 + a2
    def h(k: int) -> float:
        return math.comb(s1, k) * math.comb(s2, K - k) / math.comb(N, K)
    p = sum(h(k) for k in range(a1, min(s1, K) + 1))
    print(f"新臂 {a1}/{s1} = {a1/s1:.1%}   基线 {a2}/{s2} = {a2/s2:.1%}")
    print(f"单侧 Fisher 精确 p = {p:.4f}（观测格 {h(a1):.4f}）")
    print("p<0.05 才可称「新臂显著优于基线」；否则只能说「方向一致、样本不足」。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
