# -*- coding: utf-8 -*-
"""`plans/664`：**M8 长句切分** 与 **M7+M8 交替**——能不能把 `a_w1_fin` 的 `sent_cv` 顶到人类 0.592。

只报读数，不打印正文。判据见 `plans/664`。
"""
import json
import os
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
TAG = "a_w1_fin"


def sent_cv(t):
    ss = [s for s in CO.split_sents(t) if s.strip()]
    L = [G.CJK(s) for s in ss] or [0]
    m = sum(L) / len(L)
    sd = st.pstdev(L) if len(L) > 1 else 0.0
    return sd / m if m else 0.0


def ok_gate(t):
    n = G.CJK(t)
    if not (600 <= n <= 900):
        return False, "len"
    if cue_c3(t)[0] != 0:
        return False, "c3"
    o = BS.feat(t)["O3c"]
    if not (BAND[0] <= o <= BAND[1]):
        return False, "o3c"
    return True, ""


def merge_moves(t):
    ss = CO.split_sents(t)
    out = []
    for i in range(len(ss) - 1):
        a, b = ss[i], ss[i + 1]
        if a.strip() and b.strip() and a.rstrip()[-1:] in SENT_END:
            out.append((G.CJK(a) + G.CJK(b), i))
    out.sort()
    return [i for _, i in out]


def do_merge(t, i):
    ss = CO.split_sents(t)
    a, b = ss[i], ss[i + 1]
    return "".join(ss[:i]) + a.rstrip()[:-1] + "，" + b.lstrip() + "".join(ss[i + 2:])


def split_moves(t):
    """返回 [(离句中点距离, 句索引, 逗号位置)]，只取 ≥40 字且含「，」的句子。"""
    ss = CO.split_sents(t)
    out = []
    for i, s in enumerate(ss):
        if G.CJK(s) < 40:
            continue
        poss = [j for j, ch in enumerate(s) if ch == "，"]
        if not poss:
            continue
        mid = len(s) / 2.0
        j = min(poss, key=lambda k: abs(k - mid))
        out.append((abs(j - mid), i, j))
    out.sort()
    return [(i, j) for _, i, j in out]


def do_split(t, i, j):
    ss = CO.split_sents(t)
    s = ss[i]
    return "".join(ss[:i]) + s[:j] + "。" + s[j + 1:] + "".join(ss[i + 1:])


def step(t, kind):
    """尝试一类操作，返回 (新文本或 None, 被挡的门)"""
    blocked = ""
    base = sent_cv(t)
    moves = merge_moves(t) if kind == "M7" else split_moves(t)
    for mv in moves:
        cand = do_merge(t, mv) if kind == "M7" else do_split(t, mv[0], mv[1])
        ok, why = ok_gate(cand)
        if ok and sent_cv(cand) > base:
            return cand, ""
        if not ok:
            blocked = why
    return None, blocked


def run(t, kinds, target, max_ops=MAX_OPS):
    cur, used, blocks = t, 0, {"len": 0, "c3": 0, "o3c": 0}
    while used < max_ops and sent_cv(cur) < target:
        moved = False
        for k in kinds:
            nxt, why = step(cur, k)
            if nxt:
                cur = nxt
                used += 1
                moved = True
                break
            if why:
                blocks[why] += 1
        if not moved:
            break
    ok, why = ok_gate(cur)
    return cur, used, ok and sent_cv(cur) >= target, sent_cv(cur), ok, blocks


def main() -> int:
    d = os.path.join(ROOT, "results", "pool_n19", TAG)
    fs = sorted(f for f in os.listdir(d) if f.endswith(".md") and not f.startswith("."))
    rows = []
    for f in fs:
        t = open(os.path.join(d, f), encoding="utf-8-sig").read().strip()
        cv0 = sent_cv(t)
        _, used8, hit8, cv8, ok8, b8 = run(t, ["M8"], 9.99, MAX_OPS)      # M8 单独跑满
        _, useda, hita, cva, oka, ba = run(t, ["M7", "M8"], HUMAN_CV)      # 交替到人类
        rows.append(dict(f=f, cv0=cv0, cv8=cv8, ok8=ok8, used8=used8, cv_a=cva, ok_a=oka,
                         used_a=useda, hit_a=hita, b8=b8, ba=ba))
    n = len(rows)
    print("%s n=%d ｜初始 cv 中位 %.3f" % (TAG, n, st.median(r["cv0"] for r in rows)))
    print("M8 单独：cv 中位 %.3f（Δ %+.3f）、严格率 %.1f%%"
          % (st.median(r["cv8"] for r in rows),
             st.median(r["cv8"] for r in rows) - st.median(r["cv0"] for r in rows),
             100 * sum(r["ok8"] for r in rows) / n))
    hit = sum(1 for r in rows if r["hit_a"])
    print("**M7+M8 交替到 cv ≥%.3f：%d/%d = %.1f%%**" % (HUMAN_CV, hit, n, 100 * hit / n))
    h = [r for r in rows if r["hit_a"]]
    if h:
        print("成功稿：cv 中位 %.3f、90 分位 %.3f、操作次数中位 %.1f、最终严格率 %.1f%%"
              % (st.median(r["cv_a"] for r in h), sorted(r["cv_a"] for r in h)[int(.9 * (len(h) - 1))],
                 st.median(r["used_a"] for r in h), 100 * sum(r["ok_a"] for r in h) / len(h)))
    allcv = sorted(r["cv_a"] for r in rows)
    print("全体（交替）：cv 中位 %.3f、90 分位 %.3f、最大 %.3f；最终严格率 %.1f%%"
          % (st.median(allcv), allcv[int(.9 * (n - 1))], allcv[-1], 100 * sum(r["ok_a"] for r in rows) / n))
    for k, nm in (("len", "长度门"), ("c3", "C3 门"), ("o3c", "O3c 门")):
        print("被 %s 挡住的操作次数合计：%d" % (nm, sum(r["ba"][k] for r in rows)))
    p = os.path.join(ROOT, "results", "qa_humanregion2.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(dict(tag=TAG, n=n, hit=hit, rate=hit / n,
                       rows=[{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in rows]),
                  fh, ensure_ascii=False, indent=1)
    print("→ %s" % os.path.relpath(p, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
