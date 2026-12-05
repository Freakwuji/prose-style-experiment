# -*- coding: utf-8 -*-
"""qa_compare —— 两批稿件的**推断**工具（0 次模型调用）。

不新造指标：读数全部来自 `qa_metrics`（= `band_twoside.feat` 口径）。
本文件只做推断：Δ中位 + bootstrap 95% CI、二项率差 + Wilson CI、按观测 SD 反算 MDE。

用法：
  python -X utf8 code/qa_compare.py --a a_head_v2_s1 --b seam2_1 --json qa_p5.json
  python -X utf8 code/qa_compare.py --a a_s4_long2 --b s4_base_ref --sub 120

设计约束（写进结论时必须带）：
  · bootstrap 固定 seed=20261205 ⇒ 同输入同输出（可复现）；
  · 两批独立、n 不等时按各自 n 重抽样（**不是**配对）；
  · MDE = 2.8·SD·√(2/n)，n 取较小的一方（保守）。
"""
from __future__ import annotations

import argparse
import json
import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_metrics as Q   # noqa: E402

AXES = ("O3c", "O3", "S1", "C3", "C2", "C", "Bc", "ci")
SEED = 20261205
BOOT = 2000


def boot_ci(xs: list[float], ys: list[float], reps: int = BOOT) -> tuple[float, float]:
    rng = random.Random(SEED)
    nx, ny = len(xs), len(ys)
    out = []
    for _ in range(reps):
        mx = st.median([xs[rng.randrange(nx)] for _ in range(nx)])
        my = st.median([ys[rng.randrange(ny)] for _ in range(ny)])
        out.append(mx - my)
    out.sort()
    lo = out[int(0.025 * reps)]
    hi = out[int(0.975 * reps) - 1]
    return lo, hi


def wilson(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = k / n
    z = 1.96
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return max(0.0, c - h), min(1.0, c + h)


def compare(a_tag: str, b_tag: str, sub: int | None = None) -> dict:
    A, B = Q.load(a_tag), Q.load(b_tag)
    if sub:
        A, B = A[:sub], B[:sub]
    if not A or not B:
        print("!! 缺稿：%s=%d  %s=%d" % (a_tag, len(A), b_tag, len(B)))
        return {}
    n = min(len(A), len(B))
    res = {"a": a_tag, "b": b_tag, "n_a": len(A), "n_b": len(B), "boot": BOOT, "seed": SEED,
           "axes": {}, "rates": {}}

    print("== %s (n=%d)  vs  %s (n=%d)   [bootstrap %d, seed %d]"
          % (a_tag, len(A), b_tag, len(B), BOOT, SEED))
    for k in AXES:
        xs, ys = Q.col(A, k), Q.col(B, k)
        d = st.median(xs) - st.median(ys)
        lo, hi = boot_ci(xs, ys)
        sd = (st.pstdev(xs) ** 2 + st.pstdev(ys) ** 2) ** 0.5          # noqa: RUF005
        mde = 2.8 * sd * (2.0 / n) ** 0.5
        sig = "**" if (lo > 0 or hi < 0) else "  "
        res["axes"][k] = {"med_a": st.median(xs), "med_b": st.median(ys),
                          "delta": d, "ci": [lo, hi], "mde": mde,
                          "beyond_mde": abs(d) >= mde, "ci_excl_0": (lo > 0 or hi < 0)}
        print("  %-4s %8.2f vs %8.2f  Δ=%+7.2f  CI[%+7.2f,%+7.2f]  MDE %.2f %s%s"
              % (k, st.median(xs), st.median(ys), d, lo, hi, mde,
                 "超MDE" if abs(d) >= mde else "      ", sig))

    for name, fn in (("长度门", Q.len_ok), ("干净稿", Q.clean)):
        ka = len([r for r in A if fn(r)])
        kb = len([r for r in B if fn(r)])
        pa, pb = ka / len(A), kb / len(B)
        la, ha = wilson(ka, len(A))
        lb, hb = wilson(kb, len(B))
        mde = 2.8 * ((pa * (1 - pa) + pb * (1 - pb)) / 2 * 2 / n) ** 0.5
        res["rates"][name] = {"a": pa, "b": pb, "delta": pa - pb,
                              "ci_a": [la, ha], "ci_b": [lb, hb], "mde": mde,
                              "beyond_mde": abs(pa - pb) >= mde}
        print("  %-6s %5.1f%% vs %5.1f%%  Δ=%+5.1fpp  A_CI[%4.1f,%4.1f]  B_CI[%4.1f,%4.1f]  MDE %.1fpp %s"
              % (name, pa * 100, pb * 100, (pa - pb) * 100, la * 100, ha * 100,
                 lb * 100, hb * 100, mde * 100, "超MDE" if abs(pa - pb) >= mde else ""))
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--sub", type=int, default=None, help="两批各取前 N 份以对齐 n")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    r = compare(a.a, a.b, a.sub)
    if r and a.json:
        p = ROOT / "results" / (a.json if a.json.endswith(".json") else a.json + ".json")
        p.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ " + str(p.relative_to(ROOT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
