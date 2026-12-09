# -*- coding: utf-8 -*-
"""`plans/690`：**多采样 + 选择器**——同一骨架 3 篇候选，按可自动算的三道门挑一篇。

0 calls。只报读数，不打印正文。
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS       # noqa: E402
import gen_pool_n19 as G        # noqa: E402
from cue_detect import cue_c3   # noqa: E402

ARMS = ["a_lenctl", "a_len780", "a_lockin"]
LO, HI = 600, 900
WIN = (764, 809)
BAND = (39.13, 78.26)
TARGET = 780


def load(tag):
    d = os.path.join(ROOT, "results", "pool_n19", tag)
    out = {}
    for f in sorted(os.listdir(d)):
        if not re.match(r"s.*c.*\.md$", f):
            continue
        t = open(os.path.join(d, f), encoding="utf-8-sig").read().strip()
        out[f] = dict(len=G.CJK(t), c3=cue_c3(t)[0], o3c=float(BS.feat(t)["O3c"]))
    return out


def ok(d, lo=LO, hi=HI):
    return lo <= d["len"] <= hi and d["c3"] == 0 and BAND[0] <= d["o3c"] <= BAND[1]


def main() -> int:
    arms = {t: load(t) for t in ARMS}
    names = sorted(set.intersection(*[set(a) for a in arms.values()]))
    rows = []
    for n in names:
        cands = [dict(arm=t, **arms[t][n]) for t in ARMS]
        pick_a = min(cands, key=lambda c: abs(c["len"] - TARGET))
        z = [c for c in cands if c["c3"] == 0]
        pick_b = min(z or cands, key=lambda c: abs(c["len"] - TARGET))
        good = [c for c in cands if ok(c)]
        if good:
            pick_c = good[0]
            how = "pass"
        else:
            pick_c = min(cands, key=lambda c: (max(0, LO - c["len"]) + max(0, c["len"] - HI)
                                               + (0 if BAND[0] <= c["o3c"] <= BAND[1]
                                                  else min(abs(c["o3c"] - BAND[0]), abs(c["o3c"] - BAND[1])))))
            how = "closest"
        rows.append(dict(name=n, a=pick_a, b=pick_b, c=pick_c, how=how, cands=cands))
    k = len(rows)

    def rate(pick, lo=LO, hi=HI, strict=True):
        if strict:
            return sum(1 for r in rows if ok(r[pick], lo, hi)) / k
        return sum(1 for r in rows if lo <= r[pick]["len"] <= hi) / k

    out = {}
    print("骨架 %d 个 × 3 臂 = %d 篇候选" % (k, 3 * k))
    for t in ARMS:
        st = sum(1 for r in rows if ok(r["cands"][ARMS.index(t)])) / k
        win = sum(1 for r in rows if WIN[0] <= r["cands"][ARMS.index(t)]["len"] <= WIN[1]) / k
        out[t] = dict(strict=round(st, 4), win=round(win, 4))
        print("  k=1 %-10s 三档严格率 %5.1f%% ｜落窗率(764–809) %5.1f%%" % (t, 100 * st, 100 * win))
    for tag, pick in (("A 只看长度", "a"), ("B 长度+C3", "b"), ("C 三门", "c")):
        st = rate(pick)
        win = rate(pick, WIN[0], WIN[1], strict=False)
        lenok = rate(pick, LO, HI, strict=False)
        c3ok = sum(1 for r in rows if r[pick]["c3"] == 0) / k
        out[tag] = dict(strict=round(st, 4), win=round(win, 4), lenok=round(lenok, 4), c3=round(c3ok, 4))
        print("  k=3 %-12s 三档严格率 %5.1f%% ｜落窗率(764–809) %5.1f%% ｜长度门 %5.1f%% ｜C3=0 %5.1f%%"
              % (tag, 100 * st, 100 * win, 100 * lenok, 100 * c3ok))
    k1 = sum(out[t]["strict"] for t in ARMS) / len(ARMS)
    print("  k=1 三臂平均严格率 %.1f%% → k=3 选择器C %.1f%%（增益 %+.1fpp）"
          % (100 * k1, 100 * out["C 三门"]["strict"], 100 * (out["C 三门"]["strict"] - k1)))
    out["gain_k3_vs_k1"] = round(out["C 三门"]["strict"] - k1, 4)
    p = os.path.join(ROOT, "results", "qa_selector.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print("→ %s" % os.path.relpath(p, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
