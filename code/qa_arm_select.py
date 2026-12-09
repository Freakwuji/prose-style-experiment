# -*- coding: utf-8 -*-
"""`plans/831`：**选臂能否泛化**——index 1–60 选 top5 臂，index 61–120 验证 ∧。**0 calls**。

用法：python -X utf8 code/qa_arm_select.py --arms 25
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


def gates(t):
    n = G.CJK(t)
    v = BS.feat(t)["O3c"]
    c = cue_c3(t)[0]
    lg, ib, c3 = GATE[0] <= n <= GATE[1], BAND[0] <= v <= BAND[1], c == 0
    return dict(n=n, win=WIN[0] <= n <= WIN[1], sw=bool(lg and c3 and ib))


def best_of(cands):
    ok = [c for c in cands if c["sw"] and c["win"]]
    return ok[0] if ok else min(cands, key=lambda c: abs(c["n"] - 786))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", type=int, default=25)
    ap.add_argument("--split", type=int, default=60)
    ap.add_argument("--top", type=int, default=5)
    a = ap.parse_args()
    res = {}
    print("%-5s ｜%9s ｜%9s ｜%9s ｜%8s" % ("场景", "N5（选臂）", "A5（不选）", "O5（oracle）", "N5−A5"))
    print("-" * 56)
    for sc in (1, 2, 3, 4):
        pref = "s%dc" % sc
        arms = []
        for tag in sorted(os.listdir(POOL)):
            d = os.path.join(POOL, tag)
            if not tag.startswith("a_") or not os.path.isdir(d) or SKIP.search(tag):
                continue
            fs = [f for f in os.listdir(d) if re.match(r"%s\d+\.md$" % pref, f)]
            if len(fs) >= 120:
                arms.append(tag)
            if len(arms) >= a.arms:
                break
        data = {}   # arm -> idx -> gates
        for tag in arms:
            data[tag] = {}
            for i in range(1, 121):
                p = os.path.join(POOL, tag, "%s%s.md" % (pref, str(i).zfill(2)))
                if not os.path.exists(p):
                    continue
                try:
                    with open(p, encoding="utf-8-sig") as fh:
                        data[tag][i] = gates(trim(fh.read().strip()))
                except Exception:
                    continue
        tr_idx = list(range(1, a.split + 1))
        te_idx = list(range(a.split + 1, 121))

        def rate(tag, idxs):
            v = [1.0 if (data[tag][i]["sw"] and data[tag][i]["win"]) else 0.0
                 for i in idxs if i in data[tag]]
            return st.mean(v) if v else 0.0

        rank_tr = sorted(arms, key=lambda t: -rate(t, tr_idx))
        rank_te = sorted(arms, key=lambda t: -rate(t, te_idx))
        sel, alpha, orc = rank_tr[:a.top], arms[:a.top], rank_te[:a.top]

        def eval_rule(tags):
            ok = []
            for i in te_idx:
                cands = [data[t][i] for t in tags if i in data[t]]
                if cands:
                    ok.append(best_of(cands))
            win = st.mean([1.0 if c["win"] else 0.0 for c in ok]) if ok else 0.0
            sw = st.mean([1.0 if (c["sw"] and c["win"]) else 0.0 for c in ok]) if ok else 0.0
            return round(sw, 4), round(win, 4)

        n5, a5, o5 = eval_rule(sel), eval_rule(alpha), eval_rule(orc)
        d = round(n5[0] - a5[0], 4)
        print("%-5d ｜%8.1f%% ｜%8.1f%% ｜%8.1f%% ｜%+7.1fpp" %
              (sc, 100 * n5[0], 100 * a5[0], 100 * o5[0], 100 * d))
        print("       top5(训练集) = %s" % ", ".join(t[:22] for t in sel))
        print("       落窗：N5 %.1f%% / A5 %.1f%% / O5 %.1f%%\n" %
              (100 * n5[1], 100 * a5[1], 100 * o5[1]))
        res["s%d" % sc] = dict(selected=sel, alpha=alpha, oracle=orc,
                               N5_sw=n5[0], A5_sw=a5[0], O5_sw=o5[0], diff=d,
                               N5_win=n5[1], A5_win=a5[1], O5_win=o5[1],
                               train_rate={t: round(rate(t, tr_idx), 4) for t in sel},
                               test_rate={t: round(rate(t, te_idx), 4) for t in sel})
    json.dump(res, open(os.path.join(ROOT, "results", "qa_arm_select.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("→ results/qa_arm_select.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
