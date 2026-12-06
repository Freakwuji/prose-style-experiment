# -*- coding: utf-8 -*-
"""`plans/427`：文档层「长度 ↔ O3c」取舍检验。零额外调用。

用法：python -X utf8 code/qa_len_o3c.py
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
PAIRS = {
    1: ("a_p12_v2", "a_q2_s1_b"),
    2: ("a_p17_s2_base", "a_q2_s2_b"),
    3: ("a_p18_s3_base", "a_q2_s3_b"),
    4: ("a_p13_s4_base", "a_q2_s4_b"),
}
LO, HI = 39.13, 78.26


def cell(tag, scene):
    out = []
    for f in sorted((POOL / tag).glob("s%dc*.md" % scene)):
        ft = BS.feat(f.read_text(encoding="utf-8-sig"))
        out.append((float(ft["len"]), float(ft["O3c"])))
    return out


CELLS = {(s, q): cell(tag, s) for s, (a, b) in PAIRS.items() for q, tag in (("old", a), ("new", b))}


def pearson(xy):
    xs = [a for a, _ in xy]
    ys = [b for _, b in xy]
    mx, my = st.mean(xs), st.mean(ys)
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if sx == 0 or sy == 0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in xy) / (sx * sy)


def ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def spearman(xy):
    return pearson(list(zip(ranks([a for a, _ in xy]), ranks([b for _, b in xy]))))


def fisher_avg(rs):
    zs = [math.atanh(max(-0.999999, min(0.999999, r))) for r in rs]
    m = st.mean(zs)
    se = 1.0 / math.sqrt(sum(len(v) - 3 for v in CELLS.values()))
    lo, hi = m - 1.96 * se, m + 1.96 * se
    return math.tanh(m), (math.tanh(lo), math.tanh(hi))


def main() -> int:
    allxy = [p for v in CELLS.values() for p in v]
    rs_p = [pearson(v) for v in CELLS.values()]
    rs_s = [spearman(v) for v in CELLS.values()]
    rp, ci = fisher_avg(rs_p)
    rs, ci_s = fisher_avg(rs_s)
    print("文档层 n=%d" % len(allxy))
    print("  Pearson  r = %.4f（格内 Fisher 平均 %.4f，95%%CI [%.4f, %.4f]）" % (pearson(allxy), rp, *ci))
    print("  Spearman r = %.4f（格内 Fisher 平均 %.4f，95%%CI [%.4f, %.4f]）" % (spearman(allxy), rs, *ci_s))

    # 门间：长度门 vs O3c 入带
    print("\n桶                 n     O3c 均   O3c 中位   入带率")
    for name, f in (("<600", lambda l: l < 600), ("600–900", lambda l: 600 <= l <= 900), (">900", lambda l: l > 900)):
        sub = [(l, o) for l, o in allxy if f(l)]
        if not sub:
            continue
        inb = sum(1 for _, o in sub if LO <= o <= HI)
        print("%-12s %6d  %7.2f  %8.2f   %5.1f%%"
              % (name, len(sub), st.mean([o for _, o in sub]), st.median([o for _, o in sub]), 100 * inb / len(sub)))

    diffs = []
    for v in CELLS.values():
        p = [o for l, o in v if 600 <= l <= 900]
        q = [o for l, o in v if not (600 <= l <= 900)]
        if len(p) >= 5 and len(q) >= 5:
            diffs.append(100 * (sum(1 for o in p if LO <= o <= HI) / len(p)
                                - sum(1 for o in q if LO <= o <= HI) / len(q)))
    dp = st.mean(diffs) if diffs else float("nan")
    nue = len(diffs)
    print("\nP(入带|长度门过) − P(入带|不过) = %+.2fpp（%d 个可比格平均）" % (dp, nue))

    edge = [(l, o) for l, o in allxy if 600 <= l <= 900]
    r_edge = pearson(edge)
    r_edge_cells = [pearson(v) for v in CELLS.values() if sum(1 for l, _ in v if 600 <= l <= 900) >= 20]
    print("贴边（600–900 内，n=%d）Pearson r = %.4f（格内平均 %.4f，%d 格）"
          % (len(edge), r_edge, st.mean(r_edge_cells) if r_edge_cells else float("nan"), len(r_edge_cells)))

    j1 = abs(rp) < 0.20 and ci[0] <= 0 <= ci[1]
    j2 = abs(dp) < 10
    j3 = j1 and abs(st.mean(r_edge_cells) if r_edge_cells else 0) >= 0.20
    print("\nJ1：|r|=%.4f <0.20 且 CI 含 0 ⇒ %s" % (abs(rp), "成立（文档层无取舍）" if j1 else "未成立"))
    print("J2：|Δ|=%.2fpp <10 ⇒ %s" % (abs(dp), "成立（两门近似独立）" if j2 else "未成立"))
    print("J3：贴边内 |r|=%.4f ⇒ %s"
          % (abs(st.mean(r_edge_cells) if r_edge_cells else 0),
             "成立（取舍只在贴边出现）" if j3 else "未成立（贴边也无取舍）"))
    print("\n注：O3c 只取前 20 句而 len 是全文 ⇒ 先天弱相关；len 分布被提示词截断 ⇒ 相关被衰减。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
