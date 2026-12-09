# -*- coding: utf-8 -*-
"""`plans/833`：**留出集上的 k–∧ 曲线**（重复随机切分 R=200，随机 k 臂子集）。**0 calls**。

用法：python -X utf8 code/qa_k_curve.py --arms 25 --rounds 200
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
KS = (1, 5, 10, 25)


def gates(t):
    n = G.CJK(t)
    v = BS.feat(t)["O3c"]
    c = cue_c3(t)[0]
    lg, ib, c3 = GATE[0] <= n <= GATE[1], BAND[0] <= v <= BAND[1], c == 0
    return dict(n=n, win=WIN[0] <= n <= WIN[1], sw=bool(lg and c3 and ib))


def pctl(xs, q):
    xs = sorted(xs)
    k = max(0, min(len(xs) - 1, int(round(q * (len(xs) - 1)))))
    return xs[k]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", type=int, default=25)
    ap.add_argument("--rounds", type=int, default=200)
    ap.add_argument("--train", type=int, default=60)
    ap.add_argument("--seed", type=int, default=20261216)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    res = {}
    for sc in (1, 2, 3, 4):
        pref = "s%dc" % sc
        arms = []
        for tag in sorted(os.listdir(POOL)):
            d = os.path.join(POOL, tag)
            if not tag.startswith("a_") or not os.path.isdir(d) or SKIP.search(tag):
                continue
            if len([f for f in os.listdir(d) if re.match(r"%s\d+\.md$" % pref, f)]) >= 120:
                arms.append(tag)
            if len(arms) >= a.arms:
                break
        data = {}
        for tag in arms:
            data[tag] = {}
            for i in range(1, 121):
                p = os.path.join(POOL, tag, "%s%s.md" % (pref, str(i).zfill(2)))
                if os.path.exists(p):
                    try:
                        with open(p, encoding="utf-8-sig") as fh:
                            data[tag][i] = gates(trim(fh.read().strip()))
                    except Exception:
                        pass
        allidx = list(range(1, 121))
        acc = {("test", k): [] for k in KS}
        acc.update({("full", k): [] for k in KS})
        for _ in range(a.rounds):
            perm = allidx[:]
            rng.shuffle(perm)
            test = perm[:len(perm) - a.train]
            for k in KS:
                if k > len(arms):
                    continue
                sub = rng.sample(arms, k)
                for label, idxs in (("test", test), ("full", allidx)):
                    vals = []
                    for i in idxs:
                        cands = [data[t][i] for t in sub if i in data[t]]
                        if not cands:
                            continue
                        ok = [c for c in cands if c["sw"] and c["win"]]
                        pick = ok[0] if ok else min(cands, key=lambda c: abs(c["n"] - 786))
                        vals.append(1.0 if (pick["sw"] and pick["win"]) else 0.0)
                    if vals:
                        acc[(label, k)].append(st.mean(vals))
        row = {"arms": len(arms)}
        print("场景 %d（%d 臂，R=%d）" % (sc, len(arms), a.rounds))
        print("  k  ｜  验证 ∧ (均值 [5%%, 95%%])  ｜  全量 ∧  ｜  全量−留出")
        for k in KS:
            if k not in [kk for (_, kk) in acc]:
                continue
            t = acc.get(("test", k), [])
            f = acc.get(("full", k), [])
            if not t:
                continue
            row["k%d" % k] = dict(test=round(st.mean(t), 4), test_p5=round(pctl(t, 0.05), 4),
                                  test_p95=round(pctl(t, 0.95), 4),
                                  full=round(st.mean(f), 4), diff=round(st.mean(f) - st.mean(t), 4))
            print("  %-3d｜ %5.1f%% [%4.1f, %4.1f] ｜ %6.1f%% ｜ %+6.1fpp" %
                  (k, 100 * st.mean(t), 100 * pctl(t, 0.05), 100 * pctl(t, 0.95),
                   100 * st.mean(f), 100 * (st.mean(f) - st.mean(t))))
        print()
        res["s%d" % sc] = row
    json.dump(res, open(os.path.join(ROOT, "results", "qa_k_curve.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("→ results/qa_k_curve.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
