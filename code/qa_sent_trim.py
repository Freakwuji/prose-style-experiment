# -*- coding: utf-8 -*-
"""`plans/835`：**SENT 改写 + 机械修剪能不能叠加**（用已有 SENT 稿，0 calls）。

用法：python -X utf8 code/qa_sent_trim.py
"""
from __future__ import annotations

import json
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
from qa_trim import trim           # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
WIN, GATE, BAND = (764, 809), (600, 900), (39.13, 78.26)


def gates(t):
    n = G.CJK(t)
    v = BS.feat(t)["O3c"]
    c = cue_c3(t)[0]
    lg, ib, c3 = GATE[0] <= n <= GATE[1], BAND[0] <= v <= BAND[1], c == 0
    return dict(n=n, win=WIN[0] <= n <= WIN[1], sw=bool(lg and c3 and ib), c3=c3, O3c=v)


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--suffix", default="761")
    ap.add_argument("--scenes", default="1,2,3,4")
    ap.add_argument("--out", default="qa_sent_trim.json")
    args = ap.parse_args()
    res = {}
    print("%-5s %4s ｜%7s ｜%6s ｜%13s ｜%13s ｜%8s" %
          ("场景", "篇", "μ", "σ", "落窗 原→修", "∧ 原→修", "C3=0"))
    print("-" * 74)
    for sc in [int(x) for x in args.scenes.split(",")]:
        d = os.path.join(POOL, "a_s%d_sent%s" % (sc, args.suffix))
        if not os.path.isdir(d):
            print("场景 %d：无 SENT 稿（%s）" % (sc, args.suffix))
            continue
        pref = "s%dc" % sc
        o, t = [], []
        for f in sorted(os.listdir(d)):
            if not re.match(r"%s\d+_r1\.md$" % pref, f):   # 只取第 1 轮改写
                continue
            with open(os.path.join(d, f), encoding="utf-8-sig") as fh:
                txt = fh.read().strip()
            if not txt:
                continue
            o.append(gates(txt))
            t.append(gates(trim(txt)))
        if not o:
            continue
        mu = st.mean([x["n"] for x in o])
        sd = st.pstdev([x["n"] for x in o])
        w0 = sum(1 for x in o if x["win"]) / len(o)
        w1 = sum(1 for x in t if x["win"]) / len(t)
        s0 = sum(1 for x in o if x["sw"] and x["win"]) / len(o)
        s1 = sum(1 for x in t if x["sw"] and x["win"]) / len(t)
        c0 = sum(1 for x in o if x["c3"]) / len(o)
        c1 = sum(1 for x in t if x["c3"]) / len(t)
        print("%-5d %4d ｜%7.1f ｜%6.1f ｜%6.1f→%6.1f%% ｜%6.1f→%6.1f%% ｜%6.1f→%5.1f%%" %
              (sc, len(o), mu, sd, 100 * w0, 100 * w1, 100 * s0, 100 * s1, 100 * c0, 100 * c1))
        res["s%d" % sc] = dict(n=len(o), mu=round(mu, 1), sd=round(sd, 1),
                               win0=round(w0, 4), win1=round(w1, 4),
                               sw0=round(s0, 4), sw1=round(s1, 4),
                               c3zero0=round(c0, 4), c3zero1=round(c1, 4))
    json.dump(res, open(os.path.join(ROOT, "results", args.out), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("→ results/%s" % args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
