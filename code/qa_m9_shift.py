# -*- coding: utf-8 -*-
"""`plans/672`：**M9 句界移位**（净句数不变）+ **`O3c` 越界被挡计数**（`A246` 的直接测量）。

用法：python -X utf8 code/qa_m9_shift.py <tag>
只报读数，不打印正文。
"""
import json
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
from cue_detect import cue_c3   # noqa: E402

BAND = (39.13, 78.26)
HUMAN_CV = 0.592
MAX_OPS = 8
SENT_END = "。！？"
TAG = sys.argv[1] if len(sys.argv) > 1 else "a_s2_f4"


def sent_cv(t):
    ss = [s for s in CO.split_sents(t) if s.strip()]
    L = [G.CJK(s) for s in ss] or [0]
    m = sum(L) / len(L)
    sd = st.pstdev(L) if len(L) > 1 else 0.0
    return sd / m if m else 0.0


def gate(t):
    """返回 (通过?, 原因)"""
    n = G.CJK(t)
    if not (600 <= n <= 900):
        return False, "len"
    if cue_c3(t)[0] != 0:
        return False, "c3"
    o = BS.feat(t)["O3c"]
    if not (BAND[0] <= o <= BAND[1]):
        return False, "o3c"
    return True, ""


def shift_cands(t):
    """段内把句号挪到 A 里最后一个「，」处：句数、字数不变。"""
    out = []
    for pi, par in enumerate(t.split("\n")):
        ss = [s for s in CO.split_sents(par) if s.strip()]
        for i in range(len(ss) - 1):
            a, b = ss[i], ss[i + 1]
            if a.rstrip()[-1:] not in SENT_END:
                continue
            j = a.rfind("，")
            if j <= 1 or j >= len(a) - 2:
                continue
            head = a[:j] + "。"
            tail = a[j + 1:] + b
            if G.CJK(head) < 3 or G.CJK(tail) < 3:
                continue
            newpar = "".join(ss[:i]) + head + tail + "".join(ss[i + 2:])
            ps = t.split("\n")
            ps[pi] = newpar
            out.append("\n".join(ps))
    return out


def run(t, target=HUMAN_CV, max_ops=MAX_OPS):
    cur, used = t, 0
    blocks = {"len": 0, "c3": 0, "o3c": 0}
    gate_calls = 0
    while used < max_ops and sent_cv(cur) < target:
        base = sent_cv(cur)
        moved = False
        for cand in shift_cands(cur):
            gate_calls += 1
            ok, why = gate(cand)
            if not ok:
                blocks[why] += 1
                continue
            if sent_cv(cand) > base:
                cur = cand
                used += 1
                moved = True
                break
        if not moved:
            break
    ok, why = gate(cur)
    return cur, used, ok and sent_cv(cur) >= target, ok, blocks, gate_calls


def auc(mach, hum):
    tot = 0.0
    for a in mach:
        for b in hum:
            tot += 1.0 if a > b else (0.5 if a == b else 0.0)
    return tot / (len(mach) * len(hum))


def feats(t):
    o = BS.feat(t)["O3c"]
    n = G.CJK(t)
    ss = [s for s in CO.split_sents(t) if s.strip()]
    L = [G.CJK(s) for s in ss] or [0]
    return dict(sent_cv=sent_cv(t), len=float(n), o3c=float(o))


def load(tag, human=False):
    d = os.path.join(ROOT, "results", "pool_n19", tag)
    return [open(os.path.join(d, f), encoding="utf-8-sig").read().strip()
            for f in sorted(os.listdir(d)) if re.match(r"s.*c.*\.md$", f)]


def main() -> int:
    hum = [feats(t) for t in load("a_human_pub_3a")]
    src = load(TAG)
    before = [feats(t) for t in src]
    after, hits, sok = [], 0, 0
    tot_blocks = {"len": 0, "c3": 0, "o3c": 0}
    gate_calls = 0
    for t in src:
        t2, used, hit, ok, blocks, gc = run(t)
        after.append(feats(t2))
        hits += hit
        sok += ok
        gate_calls += gc
        for k in blocks:
            tot_blocks[k] += blocks[k]
    n = len(src)
    print("%s n=%d ｜M9 句界移位：达标 %d/%d=%.1f%% ｜最终严格率 %.1f%%" % (TAG, n, hits, n, 100 * hits / n, 100 * sok / n))
    for k in ("sent_cv", "len", "o3c"):
        h = [f[k] for f in hum]
        m0 = [f[k] for f in before]
        m1 = [f[k] for f in after]
        a0 = max(auc(m0, h), 1 - auc(m0, h))
        a1 = max(auc(m1, h), 1 - auc(m1, h))
        print("  %-8s 术前 %.3f → 术后 %.3f（%+.3f）" % (k, a0, a1, a1 - a0))
    tb = sum(tot_blocks.values())
    print("门检 %d 次，被挡 %d 次：len %d ｜ c3 %d ｜ **o3c %d（%.1f%%）**"
          % (gate_calls, tb, tot_blocks["len"], tot_blocks["c3"], tot_blocks["o3c"],
             100 * tot_blocks["o3c"] / tb if tb else 0.0))
    p = os.path.join(ROOT, "results", "qa_m9_%s.json" % TAG)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(dict(tag=TAG, n=n, hits=hits, strict=sok / n, blocks=tot_blocks,
                       gate_calls=gate_calls), fh, ensure_ascii=False, indent=1)
    print("→ %s" % os.path.relpath(p, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
