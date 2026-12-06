# -*- coding: utf-8 -*-
"""两组比例的差：p2−p1、自助 CI、MDE（只读，零调用）。

主判决常用"某门通过率"作为结局（如 `P(C3==0)`），中位数对此无意义 ⇒ 需要比例差检验。

  · Δp = p2 − p1
  · 自助 CI：两臂各自有放回重抽，取 Δp 的 2.5/97.5 分位
  · MDE（两臂、80% 功效、α=0.05 双边）：2.8·√(p̄(1−p̄)·(1/n1+1/n2))

用法：
  python -X utf8 code/qa_rate_diff.py --a TAG1 --b TAG2 --field clean
  --field 取 clean / strict / c3zero / lenok
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_metrics as Q  # noqa: E402

SEED = 20261205
H_O3C = 55.9
LO, HI = 0.7 * H_O3C, 1.4 * H_O3C


def flag(f: dict, field: str) -> bool:
    if field == "clean":
        return Q.clean(f)
    if field == "lenok":
        return Q.len_ok(f)
    if field == "c3zero":
        return f["C3"] == 0
    if field == "strict":
        return Q.len_ok(f) and f["C3"] == 0 and LO <= f["O3c"] <= HI
    raise SystemExit("未知 field：%s" % field)


def boot_diff(xs, ys, reps: int = 4000):
    rng = random.Random(SEED)
    n1, n2 = len(xs), len(ys)
    ds = []
    for _ in range(reps):
        s1 = sum(xs[rng.randrange(n1)] for _ in range(n1)) / n1
        s2 = sum(ys[rng.randrange(n2)] for _ in range(n2)) / n2
        ds.append(s2 - s1)
    ds.sort()
    return ds[int(0.025 * reps)], ds[int(0.975 * reps)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True, help="对照臂")
    ap.add_argument("--b", required=True, help="处理臂")
    ap.add_argument("--field", default="c3zero")
    ap.add_argument("--reps", type=int, default=4000)
    a = ap.parse_args()

    xs = [1 if flag(f, a.field) else 0 for f in Q.load(a.a)]
    ys = [1 if flag(f, a.field) else 0 for f in Q.load(a.b)]
    if not xs or not ys:
        print("缺数据：%s=%d  %s=%d" % (a.a, len(xs), a.b, len(ys)))
        return 1

    n1, n2 = len(xs), len(ys)
    p1, p2 = sum(xs) / n1, sum(ys) / n2
    pbar = (sum(xs) + sum(ys)) / (n1 + n2)
    mde = 2.8 * (pbar * (1 - pbar) * (1 / n1 + 1 / n2)) ** 0.5
    lo, hi = boot_diff(xs, ys, a.reps)

    print("字段 = %s" % a.field)
    print("  对照 %-24s n=%3d  p=%.1f%%" % (a.a, n1, 100 * p1))
    print("  处理 %-24s n=%3d  p=%.1f%%" % (a.b, n2, 100 * p2))
    print("  Δp（处理−对照）= %+.1fpp   CI[%+.1f, %+.1f]   MDE %.1fpp"
          % (100 * (p2 - p1), 100 * lo, 100 * hi, 100 * mde))
    excl = (lo > 0) or (hi < 0)
    over = abs(p2 - p1) > mde
    if excl and over:
        v = "✅ CI 排除 0 且超 MDE"
    elif excl:
        v = "CI 排除 0 但未超 MDE"
    else:
        v = "❌ CI 含 0"
    print("  判：%s" % v)

    if p2 != p1 and mde > 0:
        need = 2 * (2.8 * (pbar * (1 - pbar)) ** 0.5 / abs(p2 - p1)) ** 2
        print("  若要判出该点估计，需约 %.0f 份/臂" % need)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
