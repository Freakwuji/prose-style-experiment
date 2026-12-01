# -*- coding: utf-8 -*-
"""指标变体：批次排名对「距离怎么算」有多敏感？

四种算法（都用同一批 288 样本、同一批作者参照窗口）：
  D60    现行：60 变量、逐字 z 化、平均 |z|
  D18    只留高频（作者 mu≥5/千）的 18 个变量
  COS    频率向量余弦距离（Evert et al. 2017：正则化/余弦是关键）
  D60m   |z| 取中位数而非均值（抗单字主导）

输出：每批中位数 + 批次排名 Spearman + 作者留出窗口中位。
用法：python code/audit_metric_variants.py
"""
from __future__ import annotations

import glob
import json
import math
import re
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from batch import _freqs, delta_profile           # noqa: E402
from run_batch import profile                     # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def pearson(x, y):
    mx, my = st.mean(x), st.mean(y)
    num = sum((a - mx) * (b - my) for a, b in zip(x, y))
    dx = sum((a - mx) ** 2 for a in x) ** 0.5
    dy = sum((b - my) ** 2 for b in y) ** 0.5
    return num / (dx * dy) if dx * dy else float("nan")


def spearman(x, y):
    def rank(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2.0 + 1
            i = j + 1
        return r
    return pearson(rank(x), rank(y))


def d60(f, mu, sd):
    return st.mean([abs(f[i] - mu[i]) / sd[i] for i in range(len(mu))])


def d60m(f, mu, sd):
    return st.median([abs(f[i] - mu[i]) / sd[i] for i in range(len(mu))])


def cos(f, mu):
    a = math.sqrt(sum(x * x for x in f))
    b = math.sqrt(sum(x * x for x in mu))
    if not a or not b:
        return float("nan")
    return 1.0 - sum(x * y for x, y in zip(f, mu)) / (a * b)


def main():
    vocab, mu, sd = profile()
    # 作者参照窗口（与 profile() 同源）
    import json as _j
    allp = _j.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    sys.path.insert(0, str(ROOT / "code"))
    from split_liucixin import SRC, split_works
    from run_batch import author_windows
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    ref = author_windows(allp["pools"]["reference"]["nums"], by)
    held = author_windows(allp.get("hold_out_nums", []), by)

    idx_hi = [i for i in range(len(vocab)) if mu[i] >= 5.0]
    vh = [vocab[i] for i in idx_hi]
    muh, sdh = delta_profile(ref, vh)
    mu18 = [mu[i] for i in idx_hi]
    sd18 = [sd[i] for i in idx_hi]
    # 只用高频变量时，参照池的 mu/sd 与全 60 变量对应位置一致（同批窗口）

    def all4(t):
        f = _freqs(t, vocab)
        fh = _freqs(t, vh)
        return dict(D60=d60(f, mu, sd), D18=d60(fh, mu18, sd18),
                    COS=cos(f, mu), D60m=d60m(f, mu, sd))

    rows = []
    for d in sorted(glob.glob(str(RES / "samples_reg*")),
                    key=lambda p: int(re.search(r"reg(\d+)", p).group(1))):
        b = re.search(r"(reg\d+)", d).group(1)
        mp = RES / f"prompts_{b}" / "_meta.json"
        if not mp.exists():
            continue
        meta = json.loads(mp.read_text(encoding="utf-8"))
        ss = []
        for stem in meta:
            p = Path(d) / f"{stem}.md"
            if p.exists():
                ss.append(all4(p.read_text(encoding="utf-8", errors="replace")))
        if ss:
            rows.append((b, {k: st.median([x[k] for x in ss]) for k in ss[0]}))
    held4 = {k: st.median([all4(t)[k] for t in held]) for k in ("D60", "D18", "COS", "D60m")}

    print(f"变量数：60 全量；{len(vh)} 个高频（作者 mu≥5/千）")
    print(f"作者留出窗口中位：D60 {held4['D60']:.3f}  D18 {held4['D18']:.3f}  "
          f"COS {held4['COS']:.3f}  D60m {held4['D60m']:.3f}")
    print()
    print(f"{'批':<7}{'D60':>7}{'D18':>7}{'COS':>8}{'D60m':>7}")
    for b, m in rows:
        print(f"{b:<7}{m['D60']:>7.3f}{m['D18']:>7.3f}{m['COS']:>8.4f}{m['D60m']:>7.3f}")
    print()
    print("批次排名一致性（Spearman，23 批）：")
    for k in ("D18", "COS", "D60m"):
        print(f"  D60 vs {k:<5} {spearman([m['D60'] for _, m in rows], [m[k] for _, m in rows]):.3f}")
    print("  最像作者的一批：", end="")
    for k in ("D60", "D18", "COS", "D60m"):
        best = min(rows, key=lambda r: r[1][k])[0]
        print(f" {k}={best}", end="")
    print()
    print("  最不像作者的一批：", end="")
    for k in ("D60", "D18", "COS", "D60m"):
        best = max(rows, key=lambda r: r[1][k])[0]
        print(f" {k}={best}", end="")
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
