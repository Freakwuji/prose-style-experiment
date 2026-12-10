# -*- coding: utf-8 -*-
"""`plans/668`：**段落保留版**手术（`M7p`/`M8p`）——验证 `ascii`/`O3c` 漂移是否由换行压平造成。

术前/术后各算 6 个特征的人-机分离度。只报读数，不打印正文。
"""
import json
import os
import random
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS       # noqa: E402
import cohesion as CO           # noqa: E402
import gen_pool_n19 as G        # noqa: E402
from cue_detect import cue_c3   # noqa: E402

BAND = (39.13, 78.26)
HUMAN_CV = 0.592
MAX_OPS = 8
SENT_END = "。！？"
TAG = sys.argv[1] if len(sys.argv) > 1 else "a_w1_fin"
SEED = 20261213


def sent_cv(t):
    ss = [s for s in CO.split_sents(t) if s.strip()]
    L = [G.CJK(s) for s in ss] or [0]
    m = sum(L) / len(L)
    sd = st.pstdev(L) if len(L) > 1 else 0.0
    return sd / m if m else 0.0


def ok_gate(t):
    n = G.CJK(t)
    if not (600 <= n <= 900):
        return False
    if cue_c3(t)[0] != 0:
        return False
    o = BS.feat(t)["O3c"]
    return BAND[0] <= o <= BAND[1]


# ---- 段落保留的合并/切分 ----

def paras(t):
    return t.split("\n")


def p_sents(par):
    return CO.split_sents(par)


def merge_cands(t):
    """按"合并后更短优先"列出所有段内合并候选文本（段数、段序不变）。"""
    ranked = []
    for pi, par in enumerate(paras(t)):
        ss = p_sents(par)
        for i in range(len(ss) - 1):
            a, b = ss[i], ss[i + 1]
            if not a.strip() or not b.strip() or a.rstrip()[-1:] not in SENT_END:
                continue
            ranked.append((G.CJK(a) + G.CJK(b), pi, i))
    ranked.sort()
    out = []
    for _, pi, i in ranked:
        ps = paras(t)
        ss = p_sents(ps[pi])
        merged = ss[i].rstrip()[:-1] + "，" + ss[i + 1].lstrip()
        ps[pi] = "".join(ss[:i]) + merged + "".join(ss[i + 2:])
        out.append("\n".join(ps))
    return out


def split_cands(t):
    """按"切点更接近句中点优先"列出所有段内切分候选文本。"""
    ranked = []
    for pi, par in enumerate(paras(t)):
        ss = p_sents(par)
        for i, s in enumerate(ss):
            if G.CJK(s) < 40:
                continue
            poss = [j for j, ch in enumerate(s) if ch == "，"]
            if not poss:
                continue
            mid = len(s) / 2.0
            j = min(poss, key=lambda k: abs(k - mid))
            ranked.append((abs(j - mid), pi, i, j))
    ranked.sort()
    out = []
    for _, pi, i, j in ranked:
        ps = paras(t)
        ss = p_sents(ps[pi])
        s = ss[i]
        ps[pi] = "".join(ss[:i]) + s[:j] + "。" + s[j + 1:] + "".join(ss[i + 1:])
        out.append("\n".join(ps))
    return out


def run(t, target=HUMAN_CV, max_ops=MAX_OPS):
    """每次操作：按候选顺序找第一个"过门且抬高 cv"的；找不到才停（与压平版同口径）。"""
    cur, used = t, 0
    while used < max_ops and sent_cv(cur) < target:
        base = sent_cv(cur)
        moved = False
        for gen in (merge_cands, split_cands):
            for cand in gen(cur):
                if ok_gate(cand) and sent_cv(cand) > base:
                    cur = cand
                    used += 1
                    moved = True
                    break
            if moved:
                break
        if not moved:
            break
    return cur, used, ok_gate(cur) and sent_cv(cur) >= target, ok_gate(cur)


# ---- 判别力 ----

def feats(t):
    n = G.CJK(t)
    ss = [s for s in CO.split_sents(t) if s.strip()]
    L = [G.CJK(s) for s in ss] or [0]
    m = sum(L) / len(L) or 1.0
    cv = (st.pstdev(L) if len(L) > 1 else 0.0) / m
    nz = len(t) or 1
    return dict(sent_cv=cv, len=float(n),
                punct=1000.0 * sum(1 for ch in t if ch in "，。！？；：、") / nz,
                ascii=1000.0 * sum(1 for ch in t if ord(ch) < 128) / nz,
                c3=float(cue_c3(t)[0]), o3c=float(BS.feat(t)["O3c"]))


def auc(mach, hum):
    tot = 0.0
    for a in mach:
        for b in hum:
            tot += 1.0 if a > b else (0.5 if a == b else 0.0)
    return tot / (len(mach) * len(hum))


def load(tag):
    d = os.path.join(ROOT, "results", "pool_n19", tag)
    return [open(os.path.join(d, f), encoding="utf-8-sig").read().strip()
            for f in sorted(os.listdir(d)) if re.match(r"s.*c.*\.md$", f)]


def main() -> int:
    hum = [feats(t) for t in load("a_human_pub_3a")]
    src = load(TAG)
    before = [feats(t) for t in src]
    after, hits, sok = [], 0, 0
    for t in src:
        t2, used, hit, ok = run(t)
        after.append(feats(t2))
        hits += hit
        sok += ok
    n = len(src)
    print("%s n=%d ｜段落保留版：达标 %d/%d=%.1f%% ｜最终严格率 %.1f%%"
          % (TAG, n, hits, n, 100 * hits / n, 100 * sok / n))
    print("%-8s %10s %10s %10s" % ("特征", "术前", "术后", "变化"))
    res = {}
    rng = random.Random(SEED)
    for k in ("sent_cv", "len", "punct", "ascii", "c3", "o3c"):
        h = [f[k] for f in hum]
        m0 = [f[k] for f in before]
        m1 = [f[k] for f in after]
        a0 = max(auc(m0, h), 1 - auc(m0, h))
        a1 = max(auc(m1, h), 1 - auc(m1, h))
        bs = []
        for _ in range(400):
            mm = [rng.choice(m1) for _ in m1]
            hh = [rng.choice(h) for _ in h]
            v = auc(mm, hh)
            bs.append(max(v, 1 - v))
        bs.sort()
        ci = [round(bs[10], 3), round(bs[389], 3)]
        res[k] = dict(before=round(a0, 3), after=round(a1, 3), delta=round(a1 - a0, 3), ci=ci)
        print("%-8s %10.3f %10.3f %+10.3f   CI[%.3f,%.3f]" % (k, a0, a1, a1 - a0, ci[0], ci[1]))
    p = os.path.join(ROOT, "results", "qa_after_m7m8p_" + TAG + ".json")
    sys.path.insert(0, os.path.join(ROOT, "code"))
    from qa_truthguard import save_json                    # A617 写前守卫：已入库真值不许静默覆写
    save_json(p, dict(hits=hits, n=n, strict=sok / n, feats=res))
    print("→ %s" % os.path.relpath(p, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
