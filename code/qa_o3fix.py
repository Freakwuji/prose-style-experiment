# -*- coding: utf-8 -*-
"""`plans/845`：**O3c 机械校准器**——把「，」切成「。」，让相邻句实字重合落进带内。**0 calls**。

用法：
  python -X utf8 code/qa_o3fix.py                       # 四场景 880 稿
  python -X utf8 code/qa_o3fix.py --scenes 2 --out qa_o3fix_s2.json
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

import band_twoside as BS            # noqa: E402
import gen_pool_n19 as G             # noqa: E402
import cohesion as K                # noqa: E402
from cohesion import char_overlap    # noqa: E402
from cue_detect import cue_c3        # noqa: E402
from defect_axes import hz           # noqa: E402
from qa_c3fix import fix as c3fix    # noqa: E402
from qa_trim import trim             # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
WIN, GATE, BAND = (764, 809), (600, 900), (39.13, 78.26)
CENTER = 0.5 * (BAND[0] + BAND[1])
SENT_END = "。！？!?…"


def o3(t):
    """与 band_twoside.feat 逐字一致：≥20 句时取前 20 句拼接后的 char_overlap。"""
    ss = K.split_sents(t)
    return K.char_overlap("".join(ss[:20]))["O3c"] if len(ss) >= 20 else K.char_overlap(t)["O3c"]


def split_candidates(t: str):
    """所有「，」的位置（切后两段各 ≥ 8 汉字）。"""
    out = []
    for m in re.finditer("，", t):
        i = m.start()
        head = t[:i]
        j = 0
        for x in range(len(head) - 1, -1, -1):
            if head[x] in SENT_END or head[x] == "\n":
                j = x + 1
                break
        tail_end = len(t)
        for x in range(i + 1, len(t)):
            if t[x] in SENT_END or t[x] == "\n":
                tail_end = x
                break
        left, right = t[j:i], t[i + 1:tail_end]
        if len(hz(left)) >= 8 and len(hz(right)) >= 8:
            out.append(i)
    return out


def calibrate(t: str, max_steps: int = 6):
    """贪心：每步选使 |O3c−中心| 最小的切句，落带即停。返回 (新文本, 步数, O3c序列)。"""
    seq = [o3(t)]
    steps = 0
    for _ in range(max_steps):
        v = seq[-1]
        if BAND[0] <= v <= BAND[1]:
            break
        cands = split_candidates(t)
        if not cands:
            break
        best, best_v = None, None
        for i in cands:
            t2 = t[:i] + "。" + t[i + 1:]
            v2 = o3(t2)
            score = abs(v2 - CENTER)
            if best_v is None or score < best_v - 1e-9:
                best, best_v = t2, v2
        if best is None:
            break
        # 只接受「朝带内走」或「已在带内更近中心」的动作
        improved = (BAND[0] <= best_v <= BAND[1]) or (abs(best_v - CENTER) < abs(v - CENTER) - 1e-9)
        if not improved:
            break
        t = best
        seq.append(best_v)
        steps += 1
    return t, steps, seq


def pipeline(t: str):
    """C3 修复 → O3c 校准 → C3 修复 → 修剪。"""
    t, f1, _ = c3fix(t)
    t, steps, seq = calibrate(t)
    t, f2, _ = c3fix(t)
    return trim(t), steps, seq, f1 + f2


def gates(t):
    n = G.CJK(t)
    v = o3(t)
    c = cue_c3(t)[0] == 0
    lg, ib = GATE[0] <= n <= GATE[1], BAND[0] <= v <= BAND[1]
    win = WIN[0] <= n <= WIN[1]
    return dict(n=n, win=win, band=ib, c3=c, sw=bool(lg and c and ib and win), O3c=v)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suffix", default="")
    ap.add_argument("--scenes", default="1,2,3,4")
    ap.add_argument("--out", default="qa_o3fix.json")
    a = ap.parse_args()
    res = {}
    print("%-5s %4s |%13s |%14s |%11s |%9s |%7s" %
          ("场景", "篇", "O3c带 原→校", "C3=0 原→校", "∧ 原→校", "落窗 校后", "步数"))
    print("-" * 82)
    for sc in [int(x) for x in a.scenes.split(",")]:
        d = os.path.join(POOL, "a_s%d_sent880%s" % (sc, a.suffix))
        if not os.path.isdir(d):
            continue
        pref = "s%dc" % sc
        b0, b1, c0, c1, a0, a1, w1, steps_l, ns0, ns1 = [], [], [], [], [], [], [], [], [], []
        for f in sorted(os.listdir(d)):
            if not re.match(r"%s\d+_r1\.md$" % pref, f):
                continue
            with open(os.path.join(d, f), encoding="utf-8-sig") as fh:
                raw = fh.read().strip()
            if not raw:
                continue
            base = trim(raw)
            g0 = gates(base)
            t2, steps, seq, _ = pipeline(raw)
            g1 = gates(t2)
            b0.append(1.0 if g0["band"] else 0.0)
            b1.append(1.0 if g1["band"] else 0.0)
            c0.append(1.0 if g0["c3"] else 0.0)
            c1.append(1.0 if g1["c3"] else 0.0)
            a0.append(1.0 if g0["sw"] else 0.0)
            a1.append(1.0 if g1["sw"] else 0.0)
            w1.append(1.0 if g1["win"] else 0.0)
            steps_l.append(steps)
            ns0.append(len(K.split_sents(base)))
            ns1.append(len(K.split_sents(t2)))
        if not b0:
            continue
        print("%-5d %4d |%6.1f→%5.1f%% |%7.1f→%5.1f%% |%6.1f→%5.1f%% |%8.1f%% |%7.1f" %
              (sc, len(b0), 100 * st.mean(b0), 100 * st.mean(b1),
               100 * st.mean(c0), 100 * st.mean(c1),
               100 * st.mean(a0), 100 * st.mean(a1), 100 * st.mean(w1), st.mean(steps_l)))
        res["s%d" % sc] = dict(n=len(b0), band0=round(st.mean(b0), 4), band1=round(st.mean(b1), 4),
                               c3zero0=round(st.mean(c0), 4), c3zero1=round(st.mean(c1), 4),
                               sw0=round(st.mean(a0), 4), sw1=round(st.mean(a1), 4),
                               win1=round(st.mean(w1), 4), steps=round(st.mean(steps_l), 2),
                               sents0=round(st.mean(ns0), 1), sents1=round(st.mean(ns1), 1))
    json.dump(res, open(os.path.join(ROOT, "results", a.out), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("→ results/%s" % a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
