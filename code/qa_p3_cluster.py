# -*- coding: utf-8 -*-
"""`plans/401`：作者聚类后的不确定性（block bootstrap）。零调用。

用法：python -X utf8 code/qa_p3_cluster.py
"""
from __future__ import annotations

import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import build_pool_specs as BPS     # noqa: E402
import cohesion as K               # noqa: E402
import h_band_lead as HB           # noqa: E402
import qa_p3_cvgate as G           # noqa: E402

SEPS = "，、；：,;:"
SEED = 20261207
NBOOT = 2000


def auc(x, y):
    """x=机器，y=人类；返回 P(x>y)（并列平均）。"""
    allv = sorted([(v, 0) for v in x] + [(v, 1) for v in y])
    ranks = [0.0] * len(allv)
    i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        r = (i + j) / 2.0 + 1
        for k in range(i, j + 1):
            ranks[k] = r
        i = j + 1
    r1 = sum(r for (v, g), r in zip(allv, ranks) if g == 0)
    n1, n2 = len(x), len(y)
    u = r1 - n1 * (n1 + 1) / 2.0
    return u / (n1 * n2)


def pct(v, q):
    s = sorted(v)
    i = min(len(s) - 1, max(0, int(round(q / 100.0 * (len(s) - 1)))))
    return s[i]


def main() -> int:
    rng = random.Random(SEED)
    by_author = {}
    for name in HB.PEERS:
        kind, root = HB.PEERS[name]
        pairs = HB.load_files(root) if kind == "files" else HB.load_sections(root)
        v = []
        for _, t in pairs:
            if len(K.hz(t)) < 600:
                continue
            c = BPS.clip(t, 680)
            if len(K.hz(c)) >= 400:
                v.append(G.edge_cv(c, SEPS))
        by_author[name] = v
        print("  %-4s n=%3d 中位 %.4f 均 %.4f" % (name, len(v), st.median(v), st.mean(v)))

    mach_d = ROOT / "results" / "pool_n19" / "a_p12_v2"
    fs = [f for f in sorted(mach_d.glob("s1c*.md")) if ".skel" not in f.name and ".meta" not in f.name][:200]
    mach = [G.edge_cv(f.read_text(encoding="utf-8-sig"), SEPS) for f in fs]
    print("  机器 n=%d 中位 %.4f" % (len(mach), st.median(mach)))

    authors = [a for a in by_author if by_author[a]]
    pooled = [v for a in authors for v in by_author[a]]
    print("\n人类合并 n=%d 中位 %.4f" % (len(pooled), st.median(pooled)))

    # 文本级 bootstrap
    tb = []
    for _ in range(NBOOT):
        s = [pooled[rng.randrange(len(pooled))] for _ in range(len(pooled))]
        tb.append(st.median(s))
    w_text = pct(tb, 97.5) - pct(tb, 2.5)
    print("文本级 bootstrap 95%% CI [%.4f, %.4f] 宽 %.4f" % (pct(tb, 2.5), pct(tb, 97.5), w_text))

    # 作者级 t 推断
    meds = [st.median(by_author[a]) for a in authors]
    mu = st.mean(meds)
    sd = st.stdev(meds)
    se = sd / len(meds) ** 0.5
    half = 4.303 * se
    w_auth = 2 * half
    print("作者级（n=3）中位 均值 %.4f SD %.4f SE %.4f t(2)95%% CI [%.4f, %.4f] 宽 %.4f"
          % (mu, sd, se, mu - half, mu + half, w_auth))
    print("J1：作者级/文本级 宽度比 = %.2f ⇒ %s"
          % (w_auth / w_text if w_text else float("inf"),
             "文本级 CI 严重低估不确定性" if w_auth >= 2 * w_text else "两种口径差别不大"))

    # 作者级 block bootstrap 的 AUC
    base = auc(mach, pooled)
    boot = []
    for _ in range(NBOOT):
        pick = [authors[rng.randrange(len(authors))] for _ in range(len(authors))]
        y = []
        for a in pick:
            src = by_author[a]
            y.extend(src[rng.randrange(len(src))] for _ in range(len(src)))
        boot.append(auc(mach, y))
    lo, hi = pct(boot, 2.5), pct(boot, 97.5)
    print("\nAUC 点估计 %.4f；作者级 block bootstrap 95%% CI [%.4f, %.4f]" % (base, lo, hi))
    print("J2：2.5%% 分位 %.4f ⇒ %s" % (lo, "人机区分在作者聚类下仍稳健" if lo > 0.90
          else "**AUC 对作者抽样敏感，上限需下调**"))
    per = {a: auc(mach, by_author[a]) for a in authors}
    print("J3：机器 vs 单作者 最小 AUC %.4f（%s）" % (min(per.values()),
          min(per, key=per.get)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
