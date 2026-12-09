# -*- coding: utf-8 -*-
"""`plans/846`：**O3c 合并算符**——把「。」改成「，」（合并相邻句），删掉重合最低的那一对。**0 calls**。

原理：`O3c` = 相邻句两两实字 Jaccard 的**均值**（≥20 句时只看前 20 句）。
**删掉一对低值配对，均值就上升**；切句（`，`→`。`）只是重新归属、不增重合 —— `plans/845` 已实测零效（`A476`）。

用法：python -X utf8 code/qa_o3merge.py [--scenes 1,2,3,4] [--cap 44] [--out qa_o3merge.json]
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
import cohesion as K                 # noqa: E402
from cue_detect import cue_c3        # noqa: E402
from defect_axes import hz           # noqa: E402
from qa_c3fix import fix as c3fix    # noqa: E402
from qa_o3fix import o3              # noqa: E402
from qa_trim import trim             # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
WIN, GATE, BAND = (764, 809), (600, 900), (39.13, 78.26)
CENTER = 0.5 * (BAND[0] + BAND[1])


def merge_candidates(t: str, cap: int):
    """所有可合并的句末标点位置（合并后 ≤ cap 汉字，且不是段尾）。"""
    out = []
    for m in re.finditer(r"[。！？!?]", t):
        i = m.start()
        # 左侧句
        j = 0
        for x in range(i - 1, -1, -1):
            if t[x] in "。！？!?\n":
                j = x + 1
                break
        # 右侧句
        k = len(t)
        for x in range(i + 1, len(t)):
            if t[x] in "。！？!?\n":
                k = x
                break
        left, right = hz(t[j:i]), hz(t[i + 1:k])
        if not left or not right:
            continue
        if len(left) + len(right) > cap:
            continue
        out.append(i)
    return out


def merge(t: str, cap: int, max_steps: int = 12):
    """贪心合并：每步选使 |O3c−中心| 最小且朝带内走的那一个。"""
    seq = [o3(t)]
    steps = 0
    for _ in range(max_steps):
        v = seq[-1]
        if BAND[0] <= v <= BAND[1]:
            break
        cands = merge_candidates(t, cap)
        if not cands:
            break
        best, best_v = None, None
        for i in cands:
            t2 = t[:i] + "，" + t[i + 1:]
            v2 = o3(t2)
            if best_v is None or abs(v2 - CENTER) < abs(best_v - CENTER) - 1e-9:
                best, best_v = t2, v2
        if best is None:
            break
        ok = (BAND[0] <= best_v <= BAND[1]) or (abs(best_v - CENTER) < abs(v - CENTER) - 1e-9)
        if not ok:
            break
        t = best
        seq.append(best_v)
        steps += 1
    return t, steps, seq


def gates(t):
    n = G.CJK(t)
    v = o3(t)
    c = cue_c3(t)[0] == 0
    ib = BAND[0] <= v <= BAND[1]
    win = WIN[0] <= n <= WIN[1]
    lg = GATE[0] <= n <= GATE[1]
    return dict(n=n, O3c=v, band=ib, c3=c, win=win, sw=bool(lg and c and ib and win))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suffix", default="")
    ap.add_argument("--tg", type=int, default=880)
    ap.add_argument("--scenes", default="1,2,3,4")
    ap.add_argument("--cap", type=int, default=44)
    ap.add_argument("--out", default="qa_o3merge.json")
    a = ap.parse_args()
    res = {}
    print("%-5s %4s |%14s |%14s |%13s |%8s |%7s |%7s" %
          ("场景", "篇", "O3c带 原→合", "C3=0 原→合", "∧ 原→合", "落窗", "步数", "句数"))
    print("-" * 88)
    for sc in [int(x) for x in a.scenes.split(",")]:
        d = os.path.join(POOL, "a_s%d_sent%d%s" % (sc, a.tg, a.suffix))
        if not os.path.isdir(d):
            continue
        pref = "s%dc" % sc
        b0, b1, c0, c1, a0, a1, w1, stp, ns = [], [], [], [], [], [], [], [], []
        for f in sorted(os.listdir(d)):
            if not re.match(r"%s\d+_r1\.md$" % pref, f):
                continue
            with open(os.path.join(d, f), encoding="utf-8-sig") as fh:
                raw = fh.read().strip()
            if not raw:
                continue
            base, _, _ = c3fix(trim(raw))
            g0 = gates(base)
            t2, s, seq = merge(raw, a.cap)
            t2, _, _ = c3fix(t2)
            t2 = trim(t2)
            g1 = gates(t2)
            b0.append(1.0 if g0["band"] else 0.0)
            b1.append(1.0 if g1["band"] else 0.0)
            c0.append(1.0 if g0["c3"] else 0.0)
            c1.append(1.0 if g1["c3"] else 0.0)
            a0.append(1.0 if g0["sw"] else 0.0)
            a1.append(1.0 if g1["sw"] else 0.0)
            w1.append(1.0 if g1["win"] else 0.0)
            stp.append(s)
            ns.append(len(K.split_sents(t2)))
        if not b0:
            continue
        print("%-5d %4d |%6.1f→%5.1f%% |%7.1f→%5.1f%% |%6.1f→%5.1f%% |%7.1f%% |%7.1f |%7.1f" %
              (sc, len(b0), 100 * st.mean(b0), 100 * st.mean(b1),
               100 * st.mean(c0), 100 * st.mean(c1),
               100 * st.mean(a0), 100 * st.mean(a1),
               100 * st.mean(w1), st.mean(stp), st.mean(ns)))
        res["s%d" % sc] = dict(n=len(b0), band0=round(st.mean(b0), 4), band1=round(st.mean(b1), 4),
                               c3zero0=round(st.mean(c0), 4), c3zero1=round(st.mean(c1), 4),
                               sw0=round(st.mean(a0), 4), sw1=round(st.mean(a1), 4),
                               win1=round(st.mean(w1), 4), steps=round(st.mean(stp), 2),
                               sents=round(st.mean(ns), 1))
    json.dump(res, open(os.path.join(ROOT, "results", a.out), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("→ results/%s" % a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
