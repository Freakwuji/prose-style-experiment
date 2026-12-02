# -*- coding: utf-8 -*-
"""R32 配对读数：同一场景、同一长度（800–830）、同一写作者，只差「段落收口」。

用法：python code/pair_r32.py
只读，不写盘。输出逐场景配对差、均值/中位、以及 r26 对照。
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import run_batch as RB  # noqa: E402
from batch import delta, n_chars  # noqa: E402

V, MU, SD = RB.profile()


def d(path: Path) -> tuple[float, int]:
    t = path.read_text(encoding="utf-8-sig")
    return delta(t, V, MU, SD), n_chars(t)


def main() -> int:
    A = ROOT / "results" / "samples_r26"
    B = ROOT / "results" / "samples_r32"
    rows = []
    for k in range(1, 7):
        fa, fb = A / f"s{k}n4.md", B / f"s{k}n4c.md"
        if not fb.exists():
            continue
        da, na = d(fa)
        db, nb = d(fb)
        rows.append((k, na, da, nb, db, db - da))
    print("场景   r26字  r26Δ    r32字  r32Δ    Δ差(r32-r26)")
    for k, na, da, nb, db, dd in rows:
        print(f"  s{k}    {na:5d}  {da:.3f}   {nb:5d}  {db:.3f}   {dd:+.3f}")
    diffs = [r[5] for r in rows]
    print(f"\n配对 n={len(rows)}  平均 Δ差 {st.mean(diffs):+.3f}  中位 {st.median(diffs):+.3f}")
    print(f"r26 Δ 中位 {st.median([r[2] for r in rows]):.3f} → "
          f"r32 Δ 中位 {st.median([r[4] for r in rows]):.3f}")
    ok = sum(1 for r in rows if r[4] <= 0.885)
    print(f"r32 达标（≤0.885）：{ok}/{len(rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
