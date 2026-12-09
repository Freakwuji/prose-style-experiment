# -*- coding: utf-8 -*-
"""`plans/853`：**子句级修剪** —— 粒度从一整句降到一小句，直接补落窗。**0 calls**

用法：python -X utf8 code/qa_trim2.py [--scenes 2,3,4] [--suffix conf60] [--out qa_trim2.json]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G             # noqa: E402
from cue_detect import cue_c3        # noqa: E402
from qa_c3fix import fix as c3fix    # noqa: E402
from qa_o3fix import o3              # noqa: E402
from qa_o3merge import merge         # noqa: E402
from qa_trim import trim as trim_sent  # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
WIN, GATE, BAND = (764, 809), (600, 900), (39.13, 78.26)
UNIT = re.compile(r"[^，、；：。！？…\n]+[，、；：。！？…\n]?")
CUT_PUNCT = "，、；："


def trim_sub(t: str) -> str:
    """取「在子句边界处结束」的最长前缀，使其汉字数落在窗口内；否则退回句级修剪。"""
    n0 = G.CJK(t)
    if n0 <= WIN[1] and n0 >= WIN[0]:
        return t
    units = UNIT.findall(t)
    if not units:
        return trim_sent(t)
    best = None
    acc = []
    length = 0
    for u in units:
        acc.append(u)
        length += len(re.findall(r"[\u4e00-\u9fff]", u))
        tail = u.rstrip(" \t")[-1:]
        # 只在子句/句末边界处做候选
        if tail and (tail in CUT_PUNCT or tail in "。！？…"):
            if WIN[0] <= length <= WIN[1]:
                best = (list(acc), length)
            elif length > WIN[1] and best is None:
                # 已经超出且此前没有合法点：继续（句末可能有更短单位）
                pass
    if best is None:
        return trim_sent(t)
    body = "".join(best[0]).rstrip(" \t")
    while body and body[-1] in CUT_PUNCT + " \t":
        body = body[:-1]
    if body and body[-1] not in "。！？…\"":
        body += "。"
    return body


def gates(t):
    n = G.CJK(t)
    v = o3(t)
    c = cue_c3(t)[0] == 0
    lg = GATE[0] <= n <= GATE[1]
    ib = BAND[0] <= v <= BAND[1]
    win = WIN[0] <= n <= WIN[1]
    return dict(n=n, O3c=v, band=ib, c3=c, win=win, sw=bool(lg and c and ib and win))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenes", default="2,3,4")
    ap.add_argument("--suffix", default="conf60")
    ap.add_argument("--tg", type=int, default=880)
    ap.add_argument("--out", default="qa_trim2.json")
    a = ap.parse_args()
    res = {}
    print("%-4s %4s |%13s |%13s |%12s |%8s |%6s" %
          ("场景", "篇", "落窗 句→子句", "∧ 句→子句", "O3c带 句→子句", "C3=0", "删字数"))
    print("-" * 76)
    for sc in [int(x) for x in a.scenes.split(",")]:
        d = os.path.join(POOL, "a_s%d_sent%d%s" % (sc, a.tg, a.suffix))
        if not os.path.isdir(d):
            continue
        pref = "s%dc" % sc
        w0, w1, a0, a1, b0, b1, c1, cut = [], [], [], [], [], [], [], []
        for f in sorted(os.listdir(d)):
            if not re.match(r"%s\d+_r1\.md$" % pref, f):
                continue
            with open(os.path.join(d, f), encoding="utf-8-sig") as fh:
                raw = fh.read().strip()
            if not raw:
                continue
            base, _, _ = c3fix(raw)
            base, _, _ = merge(base, 44)
            base, _, _ = c3fix(base)
            g0 = gates(trim_sent(base))
            t2 = trim_sub(base)
            g1 = gates(t2)
            w0.append(1.0 if g0["win"] else 0.0)
            w1.append(1.0 if g1["win"] else 0.0)
            a0.append(1.0 if g0["sw"] else 0.0)
            a1.append(1.0 if g1["sw"] else 0.0)
            b0.append(1.0 if g0["band"] else 0.0)
            b1.append(1.0 if g1["band"] else 0.0)
            c1.append(1.0 if g1["c3"] else 0.0)
            cut.append(max(0, g0["n"] - g1["n"]))
        if not w0:
            continue
        print("%-4d %4d |%6.1f→%5.1f%% |%6.1f→%5.1f%% |%5.1f→%5.1f%% |%7.1f%% |%6.1f" %
              (sc, len(w0), 100 * st.mean(w0), 100 * st.mean(w1),
               100 * st.mean(a0), 100 * st.mean(a1),
               100 * st.mean(b0), 100 * st.mean(b1), 100 * st.mean(c1), st.mean(cut)))
        res["s%d" % sc] = dict(n=len(w0), win0=round(st.mean(w0), 4), win1=round(st.mean(w1), 4),
                               sw0=round(st.mean(a0), 4), sw1=round(st.mean(a1), 4),
                               band0=round(st.mean(b0), 4), band1=round(st.mean(b1), 4),
                               c3zero1=round(st.mean(c1), 4), cut=round(st.mean(cut), 2))
    json.dump(res, open(os.path.join(ROOT, "results", a.out), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("→ results/%s" % a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
