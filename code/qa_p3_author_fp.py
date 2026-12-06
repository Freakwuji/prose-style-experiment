# -*- coding: utf-8 -*-
"""`edge_cv` 是作者指纹还是人机指纹？（`plans/382` 执行脚本，零调用）

人类 = 三位作者各自每部作品开篇 680 字；机器 = `a_p12_v2`（场景1, n=200）。
算作者两两对称 AUC，以及机器 vs 每位作者单独。

用法：python -X utf8 code/qa_p3_author_fp.py
"""
from __future__ import annotations

import itertools
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import build_pool_specs as BPS   # noqa: E402
import cohesion as K             # noqa: E402
import h_band_lead as HB         # noqa: E402
import qa_p3_intra as P          # noqa: E402

TARGET = 680
FEATS = ["edge_cv", "clause_per_sent_sd", "sent_skew", "clause_per_sent"]


def author_texts(name):
    kind, root = HB.PEERS[name]
    pairs = HB.load_files(root) if kind == "files" else HB.load_sections(root)
    out = []
    for stem, t in pairs:
        c = BPS.clip(t, TARGET)
        if len(K.hz(c)) >= 400:
            out.append(c)
    return out


def sym_auc(a, b, key):
    """P(a > b)，对称化后返回 (对称AUC, 原始AUC)。"""
    x = [d[key] for d in a]
    y = [d[key] for d in b]
    n1, n2 = len(x), len(y)
    allv = sorted([(v, 0) for v in x] + [(v, 1) for v in y])
    ranks = [0.0] * len(allv)
    i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        r = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[k] = r
        i = j + 1
    r1 = sum(r for r, (_, lab) in zip(ranks, allv) if lab == 0)
    a_ = (r1 - n1 * (n1 + 1) / 2.0) / (n1 * n2)
    return max(a_, 1 - a_), a_


def main() -> int:
    H = {}
    for name in HB.PEERS:
        ts = author_texts(name)
        H[name] = [P.feats(t) for t in ts]
        print("  %-4s 作品 %2d 篇  edge_cv 均 %.3f 中 %.3f" %
              (name, len(ts), st.mean([d["edge_cv"] for d in H[name]]),
               st.median([d["edge_cv"] for d in H[name]])))

    mach = P.POOL
    fs = [f for f in sorted(mach.glob("s1c*.md")) if ".skel" not in f.name and ".meta" not in f.name]
    M = [P.feats(f.read_text(encoding="utf-8-sig")) for f in fs]
    print("  机器 n=%d  edge_cv 均 %.3f 中 %.3f" %
          (len(M), st.mean([d["edge_cv"] for d in M]), st.median([d["edge_cv"] for d in M])))

    print("\n=== 作者两两（对称 AUC）===")
    aa = {}
    for k in FEATS:
        best = 0.0
        line = "  %-19s" % k
        for a, b in itertools.combinations(list(H), 2):
            s, raw = sym_auc(H[a], H[b], k)
            aa[(k, a, b)] = s
            best = max(best, s)
            line += "  %s-%s %.3f" % (a, b, s)
        print(line + "   max %.3f" % best)
        aa[(k, "MAX")] = best

    print("\n=== 机器 vs 每位作者（对称 AUC）===")
    for k in FEATS:
        line = "  %-19s" % k
        for name in H:
            s, raw = sym_auc(M, H[name], k)
            line += "  %s %.3f" % (name, s)
        print(line)

    A = aa[("edge_cv", "MAX")]
    print("\nJ1：A_aa(edge_cv)=%.3f ⇒ %s" %
          (A, "作者/题材指纹（≥0.90）" if A >= 0.90 else
           ("作者间区分弱（≤0.75）" if A <= 0.75 else "未能证明（0.75–0.90）")))
    mins = [sym_auc(M, H[n], "edge_cv")[0] for n in H]
    print("J2：机器 vs 三作者 edge_cv 最小 %.3f ⇒ %s" %
          (min(mins), "机器离三位都远" if min(mins) >= 0.95 else "有作者接近机器"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
