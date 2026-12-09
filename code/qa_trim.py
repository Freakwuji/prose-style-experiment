# -*- coding: utf-8 -*-
"""`plans/825`：**机械修剪算符**——把 >809 字的稿子按句尾削到窗口内，测落窗/∧/严格/C3=0 的变化。**0 calls**。

用法：python -X utf8 code/qa_trim.py --arms 20
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS          # noqa: E402
import gen_pool_n19 as G           # noqa: E402
from cue_detect import cue_c3      # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
WIN, GATE, BAND = (764, 809), (600, 900), (39.13, 78.26)
SKIP = re.compile(r"_c3$|_rs$|_rs_c3$|k\d+$|kB$|_rew$|^a_human|sent761|selfcheck|rescue")
SENT = re.compile(r"[^。！？…\n]+[。！？…\"]*")


def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def trim(text: str) -> str:
    n = G.CJK(text)
    if n <= WIN[1]:
        return text
    sents = SENT.findall(text)
    while sents:
        cand = sents[:-1]
        if not cand:
            return text
        t = "".join(cand).rstrip()
        m = G.CJK(t)
        if m > WIN[1]:
            sents = cand
            continue
        if m < WIN[0]:
            return text
        return t
    return text


def gates(t):
    n = G.CJK(t)
    v = BS.feat(t)["O3c"]
    c = cue_c3(t)[0]
    lg, ib, c3 = GATE[0] <= n <= GATE[1], BAND[0] <= v <= BAND[1], c == 0
    return n, bool(lg and c3 and ib), bool(WIN[0] <= n <= WIN[1]), c3, round(v, 2)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", type=int, default=20)
    ap.add_argument("--n", type=int, default=120)
    a = ap.parse_args()
    res = {}
    print("%-6s %5s ｜%7s ｜%6s ｜%15s ｜%15s ｜%7s ｜%7s" %
          ("场景", "篇", "μ", "σ", "落窗 原→修", "∧ 原→修", "严格", "C3=0"))
    print("-" * 92)
    for sc in (1, 2, 3, 4):
        pref = "s%dc" % sc
        arms = []
        for tag in sorted(os.listdir(POOL)):
            d = os.path.join(POOL, tag)
            if not tag.startswith("a_") or not os.path.isdir(d) or SKIP.search(tag):
                continue
            fs = [f for f in os.listdir(d) if re.match(r"%s\d+\.md$" % pref, f)]
            if len(fs) >= a.n:
                arms.append(tag)
            if len(arms) >= a.arms:
                break
        o, t = [], []
        for tag in arms:
            for i in range(1, a.n + 1):
                p = os.path.join(POOL, tag, "%s%s.md" % (pref, str(i).zfill(2)))
                if not os.path.exists(p):
                    continue
                with open(p, encoding="utf-8-sig") as fh:
                    txt = fh.read().strip()
                o.append(gates(txt))
                t.append(gates(trim(txt)))
        if not o:
            continue
        n_o = [x[0] for x in o]
        mu, sd = st.mean(n_o), st.pstdev(n_o)
        w0 = sum(1 for x in o if x[2]) / len(o)
        w1 = sum(1 for x in t if x[2]) / len(t)
        s0 = sum(1 for x in o if x[1] and x[2]) / len(o)
        s1 = sum(1 for x in t if x[1] and x[2]) / len(t)
        g0 = sum(1 for x in o if x[1]) / len(o)
        g1 = sum(1 for x in t if x[1]) / len(t)
        c0 = sum(1 for x in o if x[3]) / len(o)
        c1 = sum(1 for x in t if x[3]) / len(t)
        pred = 1 - phi((WIN[0] - mu) / sd) if sd else 0.0
        print("%-6d %5d ｜%7.1f ｜%6.1f ｜%6.1f→%6.1f%% ｜%6.1f→%6.1f%% ｜%6.1f→%5.1f%% ｜%6.1f→%5.1f%%" %
              (sc, len(o), mu, sd, 100 * w0, 100 * w1, 100 * s0, 100 * s1, 100 * g0, 100 * g1,
               100 * c0, 100 * c1))
        print("       理论 P(n≥764) = %.1f%%（正态近似）｜臂数 %d" % (100 * pred, len(arms)))
        res["s%d" % sc] = dict(n=len(o), arms=len(arms), mu=round(mu, 1), sd=round(sd, 1),
                               win0=round(w0, 4), win1=round(w1, 4), sw0=round(s0, 4), sw1=round(s1, 4),
                               strict0=round(g0, 4), strict1=round(g1, 4),
                               c3zero0=round(c0, 4), c3zero1=round(c1, 4), pred_ge764=round(pred, 4))
    json.dump(res, open(os.path.join(ROOT, "results", "qa_trim.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("→ results/qa_trim.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
