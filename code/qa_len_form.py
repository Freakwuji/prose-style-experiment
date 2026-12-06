# -*- coding: utf-8 -*-
"""`plans/430` 读数：长度指令的**形式**（下限+自检 vs 大数），只跑 s4。零额外调用。

同时给出**同臂两次运行的变异度**（`a_lenD_1800` 与 `429` 的 `a_lenB_1800` 的 s4 子集同写法）。
用法：python -X utf8 code/qa_len_form.py
"""
from __future__ import annotations

import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS              # noqa: E402

POOL = ROOT / "results" / "pool_n19"
LO, HI = 39.13, 78.26
ARMS = [("a_lenC_floor700", "C 下限+自检", "s4"), ("a_lenD_1800", "D 大数(1800)", "s4"),
        ("a_lenB_1800", "B 大数(429 那批)", "s4")]


def load(tag, scene):
    out = []
    for f in sorted((POOL / tag).glob("%sc*.md" % scene)):
        out.append(BS.feat(f.read_text(encoding="utf-8-sig")))
    return out


def stats(docs):
    n = len(docs)
    lens = [d["len"] for d in docs]
    lg = sum(1 for l in lens if 600 <= l <= 900)
    clean = sum(1 for d in docs if 600 <= d["len"] <= 900 and d["C3"] == 0)
    strict = sum(1 for d in docs if 600 <= d["len"] <= 900 and d["C3"] == 0 and LO <= d["O3c"] <= HI)
    return dict(n=n, med=st.median(lens), mean=st.mean(lens), short=sum(1 for l in lens if l < 600),
                long_=sum(1 for l in lens if l > 900), o3=st.mean([d["O3c"] for d in docs]),
                len_rate=100 * lg / n, clean=100 * clean / n, strict=100 * strict / n, sk=strict)


def mde_prop(p1, n1, p2, n2):
    p = (p1 * n1 + p2 * n2) / (n1 + n2)
    return 100 * 2.8 * math.sqrt(max(p * (1 - p), 1e-12) * (1 / n1 + 1 / n2))


def main() -> int:
    S = {}
    for tag, name, scene in ARMS:
        docs = load(tag, scene)
        if not docs:
            print("%-18s 还没有稿子" % tag)
            continue
        S[tag] = stats(docs)
        d = S[tag]
        print("%-18s n=%3d 中位 %6.1f 均 %6.1f  不足600 %3d  超900 %2d  O3c %6.2f  长度门 %5.1f%%  干净 %5.1f%%  严格 %5.1f%%"
              % (tag, d["n"], d["med"], d["mean"], d["short"], d["long_"], d["o3"], d["len_rate"], d["clean"], d["strict"]))

    if "a_lenC_floor700" in S and "a_lenD_1800" in S:
        C, D = S["a_lenC_floor700"], S["a_lenD_1800"]
        m_len = mde_prop(C["len_rate"] / 100, C["n"], D["len_rate"] / 100, D["n"])
        m_st = mde_prop(C["strict"] / 100, C["n"], D["strict"] / 100, D["n"])
        print("\nJ1：C 中位 %.1f（要求 ≥600）与 D 中位 %.1f ⇒ %s"
              % (C["med"], D["med"], "成立" if (C["med"] >= 600 and D["med"] < 600) else "**未成立**"))
        dg = C["len_rate"] - D["len_rate"]
        print("J2：长度门率差 = %+.1fpp，MDE = %.1fpp ⇒ %s"
              % (dg, m_len, "可下结论" if abs(dg) >= m_len else "**未能证明**"))
        ds = C["strict"] - D["strict"]
        print("J3：严格率差 = %+.1fpp，MDE = %.1fpp ⇒ %s"
              % (ds, m_st, "可下结论" if abs(ds) >= m_st else "**未能证明**"))
        print("距中位 600 的门槛：C 差 %+.1f 字、D 差 %+.1f 字" % (C["med"] - 600, D["med"] - 600))

    if "a_lenD_1800" in S and "a_lenB_1800" in S:
        D, B = S["a_lenD_1800"], S["a_lenB_1800"]
        print("\n同写法两次运行（D 本批 n=%d / B 上批 n=%d）：中位 %.1f vs %.1f（差 %+.1f）、长度门 %.1f%% vs %.1f%%（差 %+.1fpp）、严格 %.1f%% vs %.1f%%（差 %+.1fpp）"
              % (D["n"], B["n"], D["med"], B["med"], D["med"] - B["med"],
                 D["len_rate"], B["len_rate"], D["len_rate"] - B["len_rate"],
                 D["strict"], B["strict"], D["strict"] - B["strict"]))
        print("⇒ 这组数是 `--seed0` 死参数下**同臂运行间变异**的经验值，今后比 MDE 时要用它兜底。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
