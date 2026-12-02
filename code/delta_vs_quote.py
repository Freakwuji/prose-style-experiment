# -*- coding: utf-8 -*-
"""Δ 与「引语占比」的关系：Δ 是不是部分在量「叙述/对话配比」？

背景：另一条线（判者 1–100）发现作者语料内部双峰——叙述段 65–95、对话密集段 35–38，
且低分真人段全是对话段。如果 Δ 也在量对话占比，那么 1a 与判者的分数就不是独立证据。

只读，现算。用法：python code/delta_vs_quote.py
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import corpus_pools as cp                                     # noqa: E402
from batch import delta                                       # noqa: E402
from gate_axes import axes                                    # noqa: E402
from metrics import n_chars, paragraphs                       # noqa: E402
from split_liucixin import SRC, split_works                   # noqa: E402

RES = ROOT / "results"
LO, HI = 780, 900


def spearman(x: list[float], y: list[float]) -> float:
    def rank(v: list[float]) -> list[float]:
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        for pos, i in enumerate(order):
            r[i] = float(pos)
        return r
    rx, ry = rank(x), rank(y)
    mx, my = st.mean(rx), st.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else 0.0


def main() -> int:
    cache = json.loads((RES / "author_profile.json").read_text(encoding="utf-8"))
    vocab, mu, sd = cache["vocab"], cache["mu"], cache["sd"]
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}

    rows = []
    for num in pools["heldout"]["nums"]:
        if num not in by:
            continue
        body, _ = cp.clean(by[num]["body"], num)
        buf = ""
        for p in paragraphs(body):
            buf = (buf + "\n" + p) if buf else p
            n = n_chars(buf)
            if n >= 700:
                if LO <= n <= HI:
                    a = axes(buf)
                    if a:
                        rows.append((float(delta(buf, vocab, mu, sd)),
                                     a.get("quote_pct", 0.0)))
                buf = ""

    d = [r[0] for r in rows]
    q = [r[1] for r in rows]
    print(f"作者同长窗口 n={len(rows)}（{LO}–{HI} 汉字）")
    rho = spearman(d, q)
    print(f"Spearman ρ(Δ, 引语%) = {rho:+.3f}")

    n = len(rows)
    idx = sorted(range(n), key=lambda i: q[i])
    k = n // 3
    groups = {"低对话（后 1/3，引语% 最低）": idx[:k],
              "中段": idx[k:n - k],
              "高对话（前 1/3）": idx[n - k:]}
    print(f"\n{'组':28s}{'n':>4s}{'引语% 中位':>10s}{'Δ 中位':>9s}{'Δ P25–P75':>16s}")
    for name, ii in groups.items():
        qs = sorted(q[i] for i in ii)
        ds = sorted(d[i] for i in ii)
        print(f"{name:28s}{len(ii):>4d}{qs[len(qs) // 2]:>10.1f}"
              f"{ds[len(ds) // 2]:>9.3f}"
              f"{f'[{ds[len(ds)//4]:.3f},{ds[3*len(ds)//4]:.3f}]':>16s}")

    # 判据口径：若把「高对话」窗口也算作达标与否的分母，达标率会怎样
    thr = 0.885
    for name, ii in groups.items():
        ok = sum(1 for i in ii if d[i] <= thr)
        print(f"  {name:26s} Δ≤0.885 的比例 {100*ok/len(ii):5.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
