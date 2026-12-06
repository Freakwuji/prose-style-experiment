# -*- coding: utf-8 -*-
"""`plans/429` 读数：两臂的长度操纵检查 + `O3c` 因果方向 + 成品率。零额外调用。

用法：python -X utf8 code/qa_len_exp.py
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
from qa_compare import wilson          # noqa: E402

POOL = ROOT / "results" / "pool_n19"
ARMS = [("a_lenA_600", 600), ("a_lenB_1800", 1800)]
LO, HI = 39.13, 78.26


def load(tag):
    docs = []
    for f in sorted((POOL / tag).glob("s*c*.md")):
        ft = BS.feat(f.read_text(encoding="utf-8-sig"))
        docs.append(ft)
    return docs


def stats(docs):
    n = len(docs)
    lens = [d["len"] for d in docs]
    o3 = [d["O3c"] for d in docs]
    lg = sum(1 for l in lens if 600 <= l <= 900)
    clean = sum(1 for d in docs if 600 <= d["len"] <= 900 and d["C3"] == 0)
    strict = sum(1 for d in docs if 600 <= d["len"] <= 900 and d["C3"] == 0 and LO <= d["O3c"] <= HI)
    return dict(n=n, med_len=st.median(lens), mean_len=st.mean(lens), sd_len=st.pstdev(lens),
                sd_o3=st.pstdev(o3), mean_o3=st.mean(o3), med_o3=st.median(o3),
                len_rate=100 * lg / n, clean=100 * clean / n, strict=100 * strict / n,
                strict_k=strict)


def mde_mean(s1, n1, s2, n2):
    return 2.8 * math.sqrt(s1 ** 2 / n1 + s2 ** 2 / n2)


def mde_prop(p1, n1, p2, n2):
    p = (p1 * n1 + p2 * n2) / (n1 + n2)
    return 100 * 2.8 * math.sqrt(max(p * (1 - p), 1e-12) * (1 / n1 + 1 / n2))


def main() -> int:
    D = {}
    for tag, tgt in ARMS:
        docs = load(tag)
        if not docs:
            print("%s 还没有稿子" % tag)
            return 1
        D[tag] = stats(docs)
        d = D[tag]
        print("%-12s 目标%5d  n=%3d  长度中位 %6.1f 均 %6.1f（SD %.1f）  O3c 均 %6.2f 中 %6.2f"
              % (tag, tgt, d["n"], d["med_len"], d["mean_len"], d["sd_len"], d["mean_o3"], d["med_o3"]))
        print("%-12s 长度门 %.1f%%  干净稿 %.1f%%  严格 %.1f%%（%d/%d）"
              % ("", d["len_rate"], d["clean"], d["strict"], d["strict_k"], d["n"]))

    A, B = D["a_lenA_600"], D["a_lenB_1800"]
    d_len = B["med_len"] - A["med_len"]
    d_o3 = B["mean_o3"] - A["mean_o3"]
    m_o3 = mde_mean(A["sd_o3"], A["n"], B["sd_o3"], B["n"])
    d_st = B["strict"] - A["strict"]
    m_st = mde_prop(A["strict"] / 100, A["n"], B["strict"] / 100, B["n"])

    print("\n── 判据 ──")
    print("J1 操纵：实现中位长度差 = %+.1f 汉字（要求 ≥200）⇒ %s"
          % (d_len, "成立" if d_len >= 200 else "**未成立**"))
    print("J2 方向：O3c 均值差（B−A）= %+.2f 点，MDE = %.2f 点，z = %.2f ⇒ %s"
          % (d_o3, m_o3, abs(d_o3) / m_o3,
             "成立" if (d_o3 <= -m_o3) else ("方向对但未达 MDE" if d_o3 < 0 else "**方向相反**")))
    print("J3 成品率：严格率差 = %+.2fpp，MDE = %.2fpp ⇒ %s"
          % (d_st, m_st, "达到 MDE 可下结论" if abs(d_st) >= m_st else "**未能证明**（|Δ|<MDE）"))
    print("\n注：两臂不可复现配对（--seed0 死参数）；只识别“被要求写长”这一条通路。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
