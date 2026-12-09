# -*- coding: utf-8 -*-
"""`plans/694`：**人类在窗内靠什么咬合**——6 个结构量的人/机分离度（AUC）。

0 calls。只报统计量，不打印正文。
"""
import json
import math
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS       # noqa: E402
import cohesion as CO           # noqa: E402
import gen_pool_n19 as G        # noqa: E402

WIN = (764, 809)
HUMAN = ["a_human_pub_3a"]
MACH = ["a_lenctl", "a_len780", "a_lockin"]
CJK = re.compile(r"[\u4e00-\u9fff]")


def feats(t):
    sents = CO.split_sents(t)
    lens = [G.CJK(s) for s in sents] or [0]
    paras = [p for p in t.split("\n") if p.strip()]
    chars = CJK.findall(t)
    ttr = len(set(chars)) / len(chars) if chars else 0.0
    # 相邻句共享实字个数的均值（未归一版）
    sh = []
    for a, b in zip(sents, sents[1:]):
        sa, sb = set(CJK.findall(a)), set(CJK.findall(b))
        sh.append(len(sa & sb))
    words = re.findall(r"[\u4e00-\u9fff]{2}", t)
    cnt = {}
    for w in words:
        cnt[w] = cnt.get(w, 0) + 1
    dup2 = sum(1 for w, c in cnt.items() if c >= 2)
    return dict(n_sent=len(sents), mean_sent=st.mean(lens), n_para=len(paras),
                ttr=ttr, shared=st.mean(sh) if sh else 0.0, dup2=dup2,
                o3c=float(BS.feat(t)["O3c"]), len=G.CJK(t))


def rows(tags):
    out = []
    for tag in tags:
        d = os.path.join(ROOT, "results", "pool_n19", tag)
        for f in sorted(os.listdir(d)):
            if not re.match(r"s.*c.*\.md$", f):
                continue
            t = open(os.path.join(d, f), encoding="utf-8-sig").read().strip()
            out.append(feats(t))
    return out


def auc(a, b):
    """AUC = P(a > b) + 0.5 P(tie)。"""
    tot = 0.0
    for x in a:
        for y in b:
            tot += 1.0 if x > y else (0.5 if x == y else 0.0)
    return tot / (len(a) * len(b))


def spearman(xs, ys):
    def rank(v):
        o = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(o):
            j = i
            while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
                j += 1
            avg = (i + j) / 2 + 1
            for t in range(i, j + 1):
                r[o[t]] = avg
            i = j + 1
        return r
    rx, ry = rank(xs), rank(ys)
    mx, my = st.mean(rx), st.mean(ry)
    num = sum((p - mx) * (q - my) for p, q in zip(rx, ry))
    den = math.sqrt(sum((p - mx) ** 2 for p in rx) * sum((q - my) ** 2 for q in ry))
    return num / den if den else 0.0


def main() -> int:
    H = rows(HUMAN)
    M = rows(MACH)
    hw = [x for x in H if WIN[0] <= x["len"] <= WIN[1]]
    mw = [x for x in M if WIN[0] <= x["len"] <= WIN[1]]
    print("人类 %d（窗内 %d）｜机器 %d（窗内 %d）" % (len(H), len(hw), len(M), len(mw)))
    rho = spearman([x["len"] for x in H], [x["o3c"] for x in H])
    print("人类内部 ρ(len, O3c) = %+.3f（n=%d）" % (rho, len(H)))
    keys = ["n_sent", "mean_sent", "n_para", "ttr", "shared", "dup2"]
    out = {"rho_len_o3c_human": round(rho, 3), "n_human_win": len(hw), "n_mach_win": len(mw)}
    print("  %-10s %8s %8s %8s %8s" % ("量", "人中位", "机中位", "比值", "分离度"))
    for k in keys:
        h = [x[k] for x in hw]
        m = [x[k] for x in mw]
        a = auc(h, m)
        sep = max(a, 1 - a)
        ratio = (st.median(h) / st.median(m)) if st.median(m) else float("inf")
        print("  %-10s %8.2f %8.2f %8.2f %8.3f" % (k, st.median(h), st.median(m), ratio, sep))
        out[k] = dict(h=round(st.median(h), 3), m=round(st.median(m), 3), sep=round(sep, 3))
    p = os.path.join(ROOT, "results", "qa_human_structure.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print("→ %s" % os.path.relpath(p, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
