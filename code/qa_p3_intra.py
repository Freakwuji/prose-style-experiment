# -*- coding: utf-8 -*-
"""B 线 P3：句内高阶特征能否超过原八轴（`plans/380` 执行脚本，零调用）。

人类 = 40 条锚段；机器 = `a_p12_v2`（场景1, n=200），按文件序奇偶切 A/B 半。
特征只在 A 半选、判决只在 B 半做。

用法：python -X utf8 code/qa_p3_intra.py
"""
from __future__ import annotations

import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS        # noqa: E402
import cohesion as K             # noqa: E402
import build_pool_specs as BPS   # noqa: E402

BASE = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
CLAUSE_SEP = "，、；：,;:"
POOL = ROOT / "results" / "pool_n19" / "a_p12_v2"


def clauses_of(t):
    out = []
    for s in K.split_sents(t):
        cur = ""
        for ch in s:
            cur += ch
            if ch in CLAUSE_SEP:
                if len(K.hz(cur)) > 0:
                    out.append(cur)
                cur = ""
        if len(K.hz(cur)) > 0:
            out.append(cur)
    return out


def bucket(n):
    return 0 if n < 8 else (1 if n <= 32 else 2)


def feats(t):
    f = {k: BS.feat(t)[k] for k in BASE}
    cls = clauses_of(t)
    L = [len(K.hz(c)) for c in cls if len(K.hz(c)) > 0]
    if len(L) < 5:
        for k in ("edge_mean", "edge_cv", "long_edge_frac", "short_edge_frac", "run_max",
                  "tri_entropy", "clause_per_sent", "clause_per_sent_sd", "sent_skew", "sent_kurt"):
            f[k] = 0.0
        return f
    m = st.mean(L)
    sd = st.stdev(L) if len(L) > 1 else 0.0
    f["edge_mean"] = m
    f["edge_cv"] = sd / m if m else 0.0
    f["long_edge_frac"] = sum(1 for x in L if x > 32) / len(L)
    f["short_edge_frac"] = sum(1 for x in L if x < 8) / len(L)
    # 同桶最长链
    bs = [bucket(x) for x in L]
    best = cur = 1
    for i in range(1, len(bs)):
        cur = cur + 1 if bs[i] == bs[i - 1] else 1
        best = max(best, cur)
    f["run_max"] = float(best)
    # 桶三元组熵
    tri = [(bs[i], bs[i + 1], bs[i + 2]) for i in range(len(bs) - 2)] or [(bs[0],)]
    cnt = {}
    for x in tri:
        cnt[x] = cnt.get(x, 0) + 1
    tot = sum(cnt.values())
    f["tri_entropy"] = -sum((c / tot) * math.log(c / tot) for c in cnt.values())
    per_sent = [sum(1 for c in K.split_sents(t) if c) and
                len([x for x in clauses_of(c) if len(K.hz(x)) > 0]) for c in K.split_sents(t)]
    per_sent = [x for x in per_sent if x]
    f["clause_per_sent"] = st.mean(per_sent) if per_sent else 0.0
    f["clause_per_sent_sd"] = st.stdev(per_sent) if len(per_sent) > 1 else 0.0
    sl = [len(K.hz(s)) for s in K.split_sents(t)]
    if len(sl) > 3:
        mu = st.mean(sl)
        s2 = st.stdev(sl)
        f["sent_skew"] = sum(((x - mu) / s2) ** 3 for x in sl) / len(sl) if s2 else 0.0
        f["sent_kurt"] = sum(((x - mu) / s2) ** 4 for x in sl) / len(sl) - 3 if s2 else 0.0
    else:
        f["sent_skew"] = f["sent_kurt"] = 0.0
    return f


def auc_ci(gen, hum, key):
    g = sorted(d[key] for d in gen)
    h = sorted(d[key] for d in hum)
    ng, nh = len(g), len(h)
    allv = sorted([(v, 0) for v in g] + [(v, 1) for v in h])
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
    rg = sum(r for r, (_, lab) in zip(ranks, allv) if lab == 0)
    a = (rg - ng * (ng + 1) / 2.0) / (ng * nh)
    q1 = a / (2 - a)
    q2 = 2 * a * a / (1 + a)
    se = math.sqrt((a * (1 - a) + (ng - 1) * (q1 - a * a) + (nh - 1) * (q2 - a * a)) / (ng * nh))
    return a, (a - 1.96 * se, a + 1.96 * se)


def main() -> int:
    hum = [feats(t) for t in BPS.human_anchors(40)]
    files = [f for f in sorted(POOL.glob("s1c*.md")) if ".skel" not in f.name and ".meta" not in f.name]
    mach = [feats(f.read_text(encoding="utf-8-sig")) for f in files]
    A, B = mach[0::2], mach[1::2]
    print("人类 %d、机器 %d（A 半 %d / B 半 %d）" % (len(hum), len(mach), len(A), len(B)))

    NEW = ["edge_mean", "edge_cv", "long_edge_frac", "short_edge_frac", "run_max",
           "tri_entropy", "clause_per_sent", "clause_per_sent_sd", "sent_skew", "sent_kurt"]
    print("\n%-16s %-22s %-22s" % ("特征", "A半 AUC[CI]", "B半 AUC[CI]"))
    res = {}
    for k in BASE + NEW:
        aA, cA = auc_ci(A, hum, k)
        aB, cB = auc_ci(B, hum, k)
        res[k] = dict(A=aA, B=aB, ciB=cB)
        print("%-16s %.3f[%.2f,%.2f]%s  %.3f[%.2f,%.2f]%s"
              % (k, aA, *cA, " " if k not in BASE else "・", aB, *cB, " " if k not in BASE else "・"))

    baseA = max(res[k]["A"] for k in BASE)
    baseB = max(res[k]["B"] for k in BASE)
    bestA = max(NEW, key=lambda k: res[k]["A"])
    print("\n基线最强：A半 %.3f / B半 %.3f" % (baseA, baseB))
    print("A 半选出的新特征：%s (A=%.3f) → B 半 %.3f [%.2f,%.2f]"
          % (bestA, res[bestA]["A"], res[bestA]["B"], *res[bestA]["ciB"]))

    j1 = res[bestA]["B"] > baseB and res[bestA]["ciB"][0] > baseB
    print("J1：%s" % ("成立（句内高阶特征超过原八轴）" if j1 else "未能证明"))
    print("J2（参照）：B 半 %.3f %s 0.823" % (res[bestA]["B"], "≥" if res[bestA]["B"] >= 0.823 else "<"))
    drift = max(abs(res[k]["A"] - res[k]["B"]) for k in res)
    print("J3：A/B 半基线最大漂移 %.3f %s" % (drift, "⇒ 半样本不稳、结论降级" if drift > 0.10 else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
