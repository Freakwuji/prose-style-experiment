# -*- coding: utf-8 -*-
"""`plans/829`：**三门择优**——k 篇里"存在一篇同时过三门"的概率。**0 calls**。

用法：python -X utf8 code/qa_and_select.py --arms 25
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

import band_twoside as BS          # noqa: E402
import gen_pool_n19 as G           # noqa: E402
from cue_detect import cue_c3      # noqa: E402
from qa_trim import trim           # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
WIN, GATE, BAND = (764, 809), (600, 900), (39.13, 78.26)
SKIP = re.compile(r"_c3$|_rs$|_rs_c3$|k\d+$|kB$|_rew$|^a_human|sent761|selfcheck|rescue")
KS = (1, 5, 10, 25)


def gates(t):
    n = G.CJK(t)
    v = BS.feat(t)["O3c"]
    c = cue_c3(t)[0]
    lg, ib, c3 = GATE[0] <= n <= GATE[1], BAND[0] <= v <= BAND[1], c == 0
    return dict(n=n, band=ib, win=WIN[0] <= n <= WIN[1], c3=c3,
                sw=bool(lg and c3 and ib), O3c=round(v, 2))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", type=int, default=25)
    ap.add_argument("--n", type=int, default=120)
    a = ap.parse_args()
    res = {}
    print("%-5s %-5s ｜%8s ｜%8s ｜%8s ｜%10s" %
          ("场景", "k", "规则A ∧", "规则B ∧", "C3=0", "O3c 带"))
    print("-" * 60)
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
            row = []
            for tag in arms:
                p = os.path.join(POOL, tag, "%s%s.md" % (pref, str(i).zfill(2)))
                if not os.path.exists(p):
                    continue
                with open(p, encoding="utf-8-sig") as fh:
                    row.append(gates(trim(fh.read().strip())))
            per_idx[i] = row
        out = {"arms": len(arms), "by_k": {}}
        for k in KS:
            if k > len(arms):
                continue
            a_win, a_sw, b_win, b_sw, c3p, bandp = [], [], [], [], [], []
            for i, row in per_idx.items():
                cand = row[:k]
                if not cand:
                    continue
                best = min(cand, key=lambda c: abs(c["n"] - 786))
                a_win.append(best["win"])
                a_sw.append(best["sw"])
                ok = [c for c in cand if c["sw"] and c["win"]]
                pick = ok[0] if ok else best
                b_win.append(pick["win"])
                b_sw.append(pick["sw"])
                c3p.append(st.mean([1.0 if c["c3"] else 0.0 for c in cand]))
                bandp.append(st.mean([1.0 if c["band"] else 0.0 for c in cand]))
            out["by_k"]["k%d" % k] = dict(
                A_win=round(st.mean(a_win), 4), A_sw=round(st.mean(a_sw), 4),
                B_win=round(st.mean(b_win), 4), B_sw=round(st.mean(b_sw), 4),
                c3zero=round(st.mean(c3p), 4), band=round(st.mean(bandp), 4))
            print("%-5d %-5d ｜%7.1f%% ｜%7.1f%% ｜%7.1f%% ｜%9.1f%%" %
                  (sc, k, 100 * st.mean(a_sw), 100 * st.mean(b_sw),
                   100 * st.mean(c3p), 100 * st.mean(bandp)))
        res["s%d" % sc] = out
        print()
    json.dump(res, open(os.path.join(ROOT, "results", "qa_and_select.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("→ results/qa_and_select.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
