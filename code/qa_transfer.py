# -*- coding: utf-8 -*-
"""`plans/803`：**跨区块搬运**——把 1–120 上选出的底稿集合搬到别的题块上直接测量。

读 `results/qa_holdout_block_s{S}.json` 里的 `chosen`（1–120 区块贪心选出的底稿），
在新区块（`--lo/--hi`）上逐 index 取这批底稿里最接近目标字数的一篇，报 ∧/落窗/严格。

**0 calls**。

用法：
  python -X utf8 code/qa_transfer.py --scene 1 --lo 121 --hi 200 --dst results/qa_transfer_s1_b121.json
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

POOL = os.path.join(ROOT, "results", "pool_n19")
WIN, GATE, BAND = (764, 809), (600, 900), (39.13, 78.26)


def gates(t):
    n = G.CJK(t)
    v = BS.feat(t)["O3c"]
    c = cue_c3(t)[0]
    lg, ib, c3 = GATE[0] <= n <= GATE[1], BAND[0] <= v <= BAND[1], c == 0
    return dict(n=n, strict=lg and c3 and ib, win=WIN[0] <= n <= WIN[1])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=1)
    ap.add_argument("--lo", type=int, default=121)
    ap.add_argument("--hi", type=int, default=200)
    ap.add_argument("--target", type=int, default=786)
    ap.add_argument("--chosen-from", default="")
    ap.add_argument("--dst", default="")
    a = ap.parse_args()
    pref = "s%dc" % a.scene
    src = a.chosen_from or os.path.join(ROOT, "results", "qa_holdout_block_s%d.json" % a.scene)
    chosen = json.load(open(src, encoding="utf-8"))["chosen"]
    print("场景 %d ｜搬运底稿 %d 个（来自 %s）\n  %s"
          % (a.scene, len(chosen), os.path.basename(src), " + ".join(chosen)))

    block = ["%s%s" % (pref, str(i).zfill(2)) for i in range(a.lo, a.hi + 1)]
    have = {}
    for t in chosen:
        for i in block:
            p = os.path.join(POOL, t, i + ".md")
            if os.path.exists(p):
                have.setdefault(t, set()).add(i)
    idx = sorted(set(block[0:0]) | {i for t in have for i in have[t]})
    idx = [i for i in idx if all(i in have.get(t, set()) for t in chosen)]
    if not idx:
        print("\n**该区块内这批底稿无共同覆盖 ⇒ 搬运不可测**")
        dst = a.dst or "results/qa_transfer_s%d_b%d.json" % (a.scene, a.lo)
        json.dump(dict(scene=a.scene, lo=a.lo, hi=a.hi, chosen=chosen, n_idx=0),
                  open(os.path.join(ROOT, dst), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("→", dst)
        return 0
    idx = sorted(idx, key=lambda s: int(re.sub(r"\D", "", s)))
    picks = []
    for i in idx:
        cand = [gates(open(os.path.join(POOL, t, i + ".md"), encoding="utf-8-sig").read().strip())
                for t in chosen if i in have.get(t, set())]
        picks.append(min(cand, key=lambda x: abs(x["n"] - a.target)))
    k = len(picks)
    res = dict(n_idx=k, strict=sum(1 for x in picks if x["strict"]) / k,
               win=sum(1 for x in picks if x["win"]) / k,
               sw=sum(1 for x in picks if x["strict"] and x["win"]) / k,
               mu=st.mean([x["n"] for x in picks]))
    print("\n区块 %d–%d：n=%d ｜严格 %.1f%% ｜落窗 %.1f%% ｜**∧ %.1f%%** ｜μ %.1f"
          % (a.lo, a.hi, k, 100 * res["strict"], 100 * res["win"], 100 * res["sw"], res["mu"]))
    dst = a.dst or "results/qa_transfer_s%d_b%d.json" % (a.scene, a.lo)
    json.dump(dict(scene=a.scene, lo=a.lo, hi=a.hi, chosen=chosen, **res),
              open(os.path.join(ROOT, dst), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→", dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
