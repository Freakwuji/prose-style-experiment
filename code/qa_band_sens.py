# -*- coding: utf-8 -*-
"""`plans/981l`：**长度带敏感性**（0 calls）——`clean∧` 是不是窗口的产物？

判据在 `plans/980l` §三 P1 **跑之前**就写死：四档窗口下，三格相对参照格的**排名与差值符号不变**
⇒ 「率列结论对窗口稳健」；任一档翻转 ⇒ 点名该窗口，改措辞。

口径：与 `code/qa_run912.py:gates` 同一条判据（`C3 == 0` 且 `39.13 ≤ O3c ≤ 78.26` 且长度落在窗口内），
文本一律取**交付口径** `scrub(AD.pipe(raw))[0]`，取稿优先级与 `qa_table954.py` 相同（`_r2d > _r2c > _lay > 原稿`）。

用法：
    python -X utf8 code/qa_band_sens.py            # 0 calls
    python -X utf8 code/qa_band_sens.py --cells a_mat3_p1 a_mat4_p1 a_mat5_p1
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS              # noqa: E402
import qa_adaptive as AD               # noqa: E402
from qa_banscrub import scrub          # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
OUT = os.path.join(ROOT, "results", "qa_band_sens981.json")
PRI = ["_r2d", "_r2c", "_lay"]
REF = "a_mat2_p1"
CELLS = ["a_mat3_p1", "a_mat4_p1", "a_mat5_p1"]

WINDOWS = [("W1_764_900", 764, 900), ("W2_700_900", 700, 900),
           ("W3_764_809", 764, 809), ("W4_全带", 0, 10 ** 9)]
O3C_LO, O3C_HI = 39.13, 78.26


def rd(p: str) -> str:
    return open(p, encoding="utf-8-sig").read().strip()


def ok(p: str) -> bool:
    return os.path.exists(p) and os.path.getsize(p) > 200


def pick(tag: str, k: int) -> str | None:
    d = os.path.join(POOL, tag)
    base = os.path.join(d, "m%02d.md" % k)
    if not ok(base):
        return None
    for suf in PRI:
        f = os.path.join(d, "m%02d%s.md" % (k, suf))
        if ok(f):
            return f
    return base


def feats(tag: str) -> list[dict]:
    out = []
    for k in range(1, 61):
        p = pick(tag, k)
        if not p:
            continue
        t = scrub(AD.pipe(rd(p)))[0]
        f = BS.feat(t)
        out.append(dict(cjk=len(re.sub(r"[^\u4e00-\u9fff]", "", t)), c3=f["C3"], o3c=f["O3c"]))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", nargs="*", default=CELLS)
    a = ap.parse_args()
    tags = [REF] + [t for t in a.cells if t != REF]

    F = {t: feats(t) for t in tags}
    res = dict(windows=[w[0] for w in WINDOWS], cells={}, verdict={})

    print("=" * 100)
    print("长度带敏感性：clean∧（%）= 交付文本满足 C3=0 ∧ O3c∈[39.13,78.26] ∧ 长度∈窗口 的比例")
    print("%-12s %5s %12s %12s %12s %12s" % ("格", "n", *[w[0] for w in WINDOWS]))
    table = {}
    for t in tags:
        row = {}
        for name, lo, hi in WINDOWS:
            hit = sum(1 for v in F[t] if v["c3"] == 0 and O3C_LO <= v["o3c"] <= O3C_HI and lo <= v["cjk"] <= hi)
            row[name] = round(100.0 * hit / len(F[t]), 1)
        table[t] = row
        res["cells"][t] = dict(n=len(F[t]), clean=row,
                               cjk_mean=round(st.mean(v["cjk"] for v in F[t]), 1),
                               cjk_min=min(v["cjk"] for v in F[t]),
                               cjk_max=max(v["cjk"] for v in F[t]),
                               c3_zero=round(100.0 * sum(1 for v in F[t] if v["c3"] == 0) / len(F[t]), 1),
                               o3c_in=round(100.0 * sum(1 for v in F[t] if O3C_LO <= v["o3c"] <= O3C_HI) / len(F[t]), 1))
        print("%-12s %5d %12.1f %12.1f %12.1f %12.1f" % (t, len(F[t]), *[row[w[0]] for w in WINDOWS]))

    print("-" * 100)
    print("判据（`plans/980l` §三 P1 跑前写死）：四档下三格相对参照的**排名与差值符号不变** ⇒ 稳健。")
    ok_all = True
    for name, _, _ in WINDOWS:
        d = {t: round(table[t][name] - table[REF][name], 1) for t in tags if t != REF}
        signs = {t: (v > 0) - (v < 0) for t, v in d.items()}
        rank = sorted(tags, key=lambda t: -table[t][name])
        stable = len(set(signs.values())) == 1
        res["verdict"][name] = dict(deltas=d, signs=signs, rank=rank, sign_stable=stable)
        ok_all &= stable
        print("  %-12s 参照 %.1f ｜ Δ %s ｜ 排名 %s ｜ 符号%s"
              % (name, table[REF][name], d, " > ".join(rank), "一致 ✅" if stable else "翻转 ❌"))
    res["verdict_all_stable"] = ok_all
    print("-" * 100)
    print("总判：%s" % ("✅ 率列结论对窗口稳健" if ok_all else "❌ 存在窗口敏感，需点名并改措辞"))
    print("=" * 100)
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→ %s" % OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
