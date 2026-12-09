# -*- coding: utf-8 -*-
"""`plans/784`：**配对 McNemar 功效分析**（0 calls）——四场景「k=1 基底 vs k 链尾」按**同 index 配对**做精确检验。

用法：
  python -X utf8 code/qa_mcnemar.py
"""
from __future__ import annotations

import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS          # noqa: E402
import gen_pool_n19 as G           # noqa: E402
from cue_detect import cue_c3      # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
WIN, GATE, BAND = (764, 809), (600, 900), (39.13, 78.26)

PAIRS = [
    # (场景, k=1 基底, 链尾, prefix)
    (1, "a_pairglue_lo", "a_s1k4_c3", "s1c"),
    (2, "a_x2full", "a_x2k6_c3", "s2c"),
    (3, "a_x3full_rs", "a_x3k6_c3", "s3c"),
    (4, "a_x4pgsoft", "a_x4k4_c3", "s4c"),
]


def read(tag: str, name: str) -> str:
    with open(os.path.join(POOL, tag, name + ".md"), encoding="utf-8-sig") as fh:
        return fh.read().strip()


def gates(t: str):
    n = G.CJK(t)
    v = BS.feat(t)["O3c"]
    c = cue_c3(t)[0]
    lg = GATE[0] <= n <= GATE[1]
    ib = BAND[0] <= v <= BAND[1]
    c3 = c == 0
    return dict(len_ok=lg, band_ok=ib, c3_ok=c3, strict=lg and c3 and ib,
                win=WIN[0] <= n <= WIN[1], n=n)


def mcnemar_exact(b: int, c: int) -> float:
    """双侧精确 McNemar：discordant b、c ⇒ Binom(b+c, 0.5)。"""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - m) / d, (c + m) / d)


def main() -> int:
    out = []
    for scene, base, tail, pref in PAIRS:
        names = sorted(f[:-3] for f in os.listdir(os.path.join(POOL, tail))
                       if f.startswith(pref) and f.endswith(".md"))
        names = [n for n in names
                 if os.path.exists(os.path.join(POOL, base, n + ".md"))]
        a = [gates(read(base, n)) for n in names]
        b = [gates(read(tail, n)) for n in names]
        rec = dict(scene=scene, base=base, tail=tail, n=len(names))
        for key in ("strict", "len_ok", "c3_ok", "band_ok", "win"):
            pa = sum(1 for x in a if x[key])
            pb = sum(1 for x in b if x[key])
            only_b = sum(1 for x, y in zip(a, b) if (not x[key]) and y[key])
            only_a = sum(1 for x, y in zip(a, b) if x[key] and (not y[key]))
            lo, hi = wilson(pb, len(names))
            rec[key] = dict(base=pa, tail=pb, base_rate=round(pa / len(names), 3),
                            tail_rate=round(pb / len(names), 3),
                            ci=round(lo, 3), ci_hi=round(hi, 3),
                            gain=only_b, loss=only_a,
                            p_mcnemar=round(mcnemar_exact(only_b, only_a), 5))
        out.append(rec)
        s = rec["strict"]
        print("场景 %d（n=%d）严格率 %d → %d（%.1f%% → %.1f%%，CI %.1f–%.1f）｜配对 +%d / −%d ｜ McNemar p=%.2g"
              % (scene, len(names), s["base"], s["tail"], 100 * s["base_rate"],
                 100 * s["tail_rate"], 100 * s["ci"], 100 * s["ci_hi"],
                 s["gain"], s["loss"], s["p_mcnemar"]))
    # 跨场景可判性（未配对，需 n）
    print()
    print("== 跨场景：要在 n 下判出 20pp 差所需样本量（α=0.05, 功效 0.8, 双侧）==")
    for p1, p2 in ((0.733, 0.433), (0.633, 0.433), (0.567, 0.433), (0.733, 0.633)):
        pbar = (p1 + p2) / 2
        n = (1.96 * math.sqrt(2 * pbar * (1 - pbar)) + 0.842 * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2 / (p1 - p2) ** 2
        print("  %.3f vs %.3f（差 %.1fpp）⇒ n/组 ≈ %d" % (p1, p2, 100 * abs(p1 - p2), math.ceil(n)))
    with open(os.path.join(ROOT, "results", "qa_mcnemar.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print("→ results/qa_mcnemar.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
