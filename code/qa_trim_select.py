# -*- coding: utf-8 -*-
"""`plans/827`：**修剪 vs 择优**——同批候选上比较 S1/S2/R1/R3 ×（不修剪/修剪）。**0 calls**。

用法：python -X utf8 code/qa_trim_select.py --arms 25
"""
from __future__ import annotations

import argparse
import json
import os
import random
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
SKIP = re.compile(r"_c3$|_rs$|_rs_c3$|k\d+$|kB$|_rew$|^a_human|sent761|selfcheck|rescue")


def gates(t):
    n = G.CJK(t)
    v = BS.feat(t)["O3c"]
    c = cue_c3(t)[0]
    lg, ib, c3 = GATE[0] <= n <= GATE[1], BAND[0] <= v <= BAND[1], c == 0
    return n, bool(lg and c3 and ib), bool(WIN[0] <= n <= WIN[1]), c3


def pick(rule, cands, rng, trimmed):
    """cands: list of (n, sw, win, c3, text)。trimmed=True 时按修剪后字数排。"""
    if rule == "S1":
        return cands[0]
    if rule == "S2":
        return cands[rng.randrange(len(cands))]
    if rule == "R1":
        return min(cands, key=lambda c: abs(c[0] - 786))
    inwin = [c for c in cands if c[2]]
    return rng.choice(inwin) if inwin else cands[rng.randrange(len(cands))]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", type=int, default=25)
    ap.add_argument("--n", type=int, default=120)
    ap.add_argument("--draws", type=int, default=30)
    ap.add_argument("--seed", type=int, default=20261216)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    res = {}
    print("%-6s %-4s ｜%7s ｜%7s ｜%7s" % ("场景", "规则", "落窗", "∧", "严格"))
    print("-" * 44)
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
        per_idx = {}
        for i in range(1, a.n + 1):
            raw, tr = [], []
            for tag in arms:
                p = os.path.join(POOL, tag, "%s%s.md" % (pref, str(i).zfill(2)))
                if not os.path.exists(p):
                    continue
                with open(p, encoding="utf-8-sig") as fh:
                    txt = fh.read().strip()
                raw.append(gates(txt))
                tr.append(gates(trim(txt)))
            per_idx[i] = (raw, tr)
        out = {}
        for label, idx in (("no-trim", 0), ("trim", 1)):
            for rule in ("S1", "S2", "R1", "R3"):
                wins, sws, sts = [], [], []
                draws = 1 if rule in ("S1", "R1") else a.draws
                for i, both in per_idx.items():
                    cands = both[idx]
                    if not cands:
                        continue
                    acc = [pick(rule, cands, rng, label == "trim") for _ in range(draws)]
                    wins.append(st.mean([1.0 if c[2] else 0.0 for c in acc]))
                    sws.append(st.mean([1.0 if (c[1] and c[2]) else 0.0 for c in acc]))
                    sts.append(st.mean([1.0 if c[1] else 0.0 for c in acc]))
                k = "%s+%s" % (label, rule)
                out[k] = dict(win=round(st.mean(wins), 4), sw=round(st.mean(sws), 4),
                              strict=round(st.mean(sts), 4))
                print("%-6d %-9s ｜%6.1f%% ｜%6.1f%% ｜%6.1f%%" %
                      (sc, k, 100 * st.mean(wins), 100 * st.mean(sws), 100 * st.mean(sts)))
        tv3 = out["trim+R1"]["win"] - out["trim+S2"]["win"]
        print("       ⇒ 纯择优净贡献（trim+R1 − trim+S2）= **%+.1fpp**\n" % (100 * tv3))
        out["tv3_pure_selection"] = round(tv3, 4)
        out["arms"] = len(arms)
        res["s%d" % sc] = out
    json.dump(res, open(os.path.join(ROOT, "results", "qa_trim_select.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("→ results/qa_trim_select.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
