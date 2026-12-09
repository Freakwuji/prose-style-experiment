# -*- coding: utf-8 -*-
"""`plans/803` 的可用形态：**只在"覆盖到 121+ 的臂"里选，然后把配方搬到没见过的题块。**

流程：
 1) 候选 = 完整覆盖 `1..H` 的臂（H 自动取"至少 3 个臂都能覆盖"的最大 40 的倍数）；
 2) **在 1–120 的奇数 index 上贪心选**（与 `qa_holdout_block.py` 同口径）；
 3) 三处测量：
    · A：1–120 奇数（样本内）
    · B：1–120 偶数（同块留出）
    · **T：121–H 全部（跨区块搬运，选的时候没看过）**

**0 calls**。

用法：python -X utf8 code/qa_transfer2.py --scene 2 --kmax 6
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
SKIP = re.compile(r"_c3$|_rs$|_rs_c3$|k\d+$|kB$|^a_human|_rew$")


def gates(t):
    n = G.CJK(t)
    v = BS.feat(t)["O3c"]
    c = cue_c3(t)[0]
    lg, ib, c3 = GATE[0] <= n <= GATE[1], BAND[0] <= v <= BAND[1], c == 0
    return dict(n=n, strict=lg and c3 and ib, win=WIN[0] <= n <= WIN[1])


def idxname(pref, i):
    return "%s%s" % (pref, str(i).zfill(2))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=2)
    ap.add_argument("--kmax", type=int, default=6)
    ap.add_argument("--target", type=int, default=786)
    ap.add_argument("--sel-hi", type=int, default=120)
    ap.add_argument("--dst", default="")
    a = ap.parse_args()
    pref = "s%dc" % a.scene
    prov = {x["tag"]: x for x in json.load(
        open(os.path.join(ROOT, "results", "qa_provenance_s%d.json" % a.scene),
             encoding="utf-8"))["rows"]}

    # 每个臂的 index 集合
    covers = {}
    for tag in sorted(os.listdir(POOL)):
        d = os.path.join(POOL, tag)
        if not tag.startswith("a_") or not os.path.isdir(d) or SKIP.search(tag):
            continue
        covers[tag] = {int(m.group(1)) for f in os.listdir(d)
                       for m in [re.match(r"%s(\d+)\.md$" % pref, f)] if m}
    # 自动定 H
    best_h = a.sel_hi
    for h in range(300, a.sel_hi, -40):
        n_ok = sum(1 for s in covers.values() if all(i in s for i in range(1, h + 1)))
        if n_ok >= 3:
            best_h = h
            break
    if best_h <= a.sel_hi:
        print("场景 %d：无臂覆盖到 %d 以上 ⇒ 跨区块搬运不可测（记录）" % (a.scene, a.sel_hi))
        dst = a.dst or "results/qa_transfer2_s%d.json" % a.scene
        json.dump(dict(scene=a.scene, h=best_h, n_arms=0),
                  open(os.path.join(ROOT, dst), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return 0

    arms = {t: {i: None for i in range(1, best_h + 1)} for t, s in covers.items()
            if all(i in s for i in range(1, best_h + 1))}
    for t in arms:
        for i in range(1, best_h + 1):
            p = os.path.join(POOL, t, idxname(pref, i) + ".md")
            with open(p, encoding="utf-8-sig") as fh:
                arms[t][i] = gates(fh.read().strip())

    par = {t: t for t in arms}

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x

    for t in arms:
        p = prov.get(t)
        if p and p.get("src") in arms and p.get("src_frac", 0) >= 0.8:
            x, y = find(t), find(p["src"])
            if x != y:
                par[x] = y
    cl = {}
    for t in arms:
        cl.setdefault(find(t), []).append(t)

    def mu(t):
        return st.mean([x["n"] for x in arms[t].values()])

    cand = sorted(min(c, key=lambda t: abs(mu(t) - a.target)) for c in cl.values())
    print("场景 %d：完整覆盖 1–%d 的臂 %d 个 ⇒ 独立底稿候选 %d 个\n"
          % (a.scene, best_h, len(arms), len(cand)))

    def evaluate(sel, idxs):
        if not idxs:
            return None
        pick = [min([arms[t][i] for t in sel], key=lambda x: abs(x["n"] - a.target)) for i in idxs]
        k = len(pick)
        return dict(n_idx=k, strict=sum(1 for x in pick if x["strict"]) / k,
                    win=sum(1 for x in pick if x["win"]) / k,
                    sw=sum(1 for x in pick if x["strict"] and x["win"]) / k,
                    mu=st.mean([x["n"] for x in pick]))

    A = [i for i in range(1, a.sel_hi + 1) if i % 2 == 1]
    B = [i for i in range(1, a.sel_hi + 1) if i % 2 == 0]
    T = list(range(a.sel_hi + 1, best_h + 1))

    sel, path = [], []
    for step in range(1, a.kmax + 1):
        trial, ev = None, None
        for t in cand:
            if t in sel:
                continue
            e = evaluate(sel + [t], A)
            if ev is None or e["sw"] > ev["sw"]:
                trial, ev = t, e
        sel.append(trial)
        eb, et = evaluate(sel, B), evaluate(sel, T)
        path.append(dict(k=step, add=trial, A=ev, B=eb, T=et))
        print("  k=%-2d +%-26s A∧ %5.1f%% ｜B∧ %5.1f%% ｜**T∧ %5.1f%%**（n=%d/%d/%d）"
              % (step, trial[:26], 100 * ev["sw"], 100 * eb["sw"], 100 * et["sw"],
                 ev["n_idx"], eb["n_idx"], et["n_idx"]))
    pk = max(path, key=lambda x: x["A"]["sw"])
    print("\nA（1–120 奇，样本内）：∧ %.1f%% ｜落窗 %.1f%%" % (100 * pk["A"]["sw"], 100 * pk["A"]["win"]))
    print("B（1–120 偶，同块留出）：∧ %.1f%% ｜落窗 %.1f%%" % (100 * pk["B"]["sw"], 100 * pk["B"]["win"]))
    print("**T（%d–%d 跨区块搬运）：∧ %.1f%% ｜落窗 %.1f%% ｜严格 %.1f%% ｜n=%d**"
          % (a.sel_hi + 1, best_h, 100 * pk["T"]["sw"], 100 * pk["T"]["win"],
             100 * pk["T"]["strict"], pk["T"]["n_idx"]))
    print("跨块差 = T∧ − B∧ = **%+.1fpp**" % (100 * (pk["T"]["sw"] - pk["B"]["sw"])))
    print("底稿：%s" % " + ".join(p["add"] for p in path[: pk["k"]]))

    dst = a.dst or "results/qa_transfer2_s%d.json" % a.scene
    json.dump(dict(scene=a.scene, h=best_h, n_arms=len(arms), n_cand=len(cand),
                   chosen=[p["add"] for p in path[: pk["k"]]], path=path, peak=pk),
              open(os.path.join(ROOT, dst), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→", dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
