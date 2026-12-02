# -*- coding: utf-8 -*-
"""数词器 v2（给写手用）：双边区间。只报「偏多/偏少」，不报轴、不报 Δ。

v1 的错：只给上限。结果写手把「的」压到 0.97/千（作者 43.10），
Δ 反而更远 —— 因为 Δ = mean|z|，少用和高频一样远。
所以这里给的是**目标值 ± 容差**，两头都要落在带内。

用法：
    python code/wordcount.py <你的文件>            # 全部 21 项
    python code/wordcount.py <你的文件> 5          # 只查 5 项（的 。 是 不 了）
    python code/wordcount.py <你的文件> 10         # 只查 10 项
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

CJK = re.compile(r"[\u4e00-\u9fff]")

SET5 = ["的", "。", "是", "不", "了"]
SET10 = SET5 + ["这", "那", "中", "就", "，"]

# (目标率, 容差比例)：落在 目标×(1±tol) 内即 OK
TARGET = {
    "的": (43.10, 0.25), "是": (12.90, 0.25), "不": (8.73, 0.30), "了": (13.66, 0.30),
    "这": (10.84, 0.30), "那": (5.82, 0.35), "中": (6.73, 0.30), "就": (4.05, 0.35),
    "过": (3.11, 0.40), "上": (7.13, 0.35), "之": (1.50, 0.50), "两": (1.80, 0.45),
    "着": (5.14, 0.40), "里": (2.28, 0.45), "得": (2.18, 0.45), "把": (1.86, 0.45),
    "她": (2.76, 0.45), "以": (2.90, 0.40),
    "，": (52.41, 0.22), "。": (20.94, 0.22), "：": (3.52, 0.50),
}


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    p = Path(sys.argv[1])
    if not p.exists():
        print("找不到文件：", p)
        return 1
    t = p.read_text(encoding="utf-8-sig", errors="replace")
    n = len(CJK.findall(t))
    if n == 0:
        print("没有汉字")
        return 1

    print(f"{p.name}  汉字 {n}")
    only = None
    if len(sys.argv) > 2:
        arg = sys.argv[2].strip()
        if arg in ("5", "10"):
            only = SET5 if arg == "5" else SET10
        elif arg == "all":
            only = None
    if only:
        print(f"（本卡只给 {len(only)} 项：{' '.join(only)}）")
    print(f"{'项':3s}{'你的率':>8s}{'目标':>7s}{'允许':>13s}{'状态':>6s}")
    bad = []
    for w, (tgt, tol) in TARGET.items():
        if only is not None and w not in only:
            continue
        r = t.count(w) * 1000.0 / n
        lo, hi = tgt * (1 - tol), tgt * (1 + tol)
        if r > hi:
            state, bad = "偏多", bad + [w]
        elif r < lo:
            state, bad = "偏少", bad + [w]
        else:
            state = "OK"
        print(f"{w:3s}{r:>8.1f}{tgt:>7.1f}{f'{lo:.1f}–{hi:.1f}':>13s}{state:>6s}")
    if bad:
        print(f"\n带外 {len(bad)} 项：{'、'.join(bad)}")
        print("偏多 → 把句子写短促、换实词；偏少 → 补足这类连接与限定，别一味求简。")
    else:
        print("\n全部落在带内。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
