# -*- coding: utf-8 -*-
"""单份文本的 Δ 分维拆解：哪个功能词/标点把它推高。

Δ = mean_i |freq_i - mu_i| / sd_i，freq 是**每千字符**的词频，所以它天然吃标点密度。
用法：python code/dims_of.py results/samples_r26/s1n4.md [...]
只读。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import run_batch as RB  # noqa: E402
from batch import n_chars  # noqa: E402

V, MU, SD = RB.profile()
WATCH = ["的", "也", "没", "还", "不", "着", "里", "两", "，", "。"]


def main() -> int:
    for arg in sys.argv[1:]:
        p = Path(arg)
        if not p.is_absolute():
            p = ROOT / p
        t = p.read_text(encoding="utf-8-sig")
        L = max(1, n_chars(t))
        rows = []
        for i, k in enumerate(V):
            f = t.count(k) * 1000.0 / L
            rows.append((abs(f - MU[i]) / SD[i] if SD[i] else 0.0, k, f, MU[i]))
        rows.sort(reverse=True)
        total = sum(r[0] for r in rows) / len(rows)
        print(f"\n{p.name}  Δ={total:.3f}（{len(rows)} 维均值，字符数 {L}）")
        top = rows[:6]
        watch = [r for r in rows if r[1] in WATCH and r not in top]
        for z, k, got, mu in top:
            print(f"  {k!r:8s} z={z:5.2f}  我 {got:7.3f}/千字  作者均值 {mu:7.3f}")
        for z, k, got, mu in watch:
            print(f"  {k!r:8s} z={z:5.2f}  我 {got:7.3f}/千字  作者均值 {mu:7.3f}   (watch)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
