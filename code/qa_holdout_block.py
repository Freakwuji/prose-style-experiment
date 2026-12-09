# -*- coding: utf-8 -*-
"""`plans/802`：**篇数对齐后的留出集**——只保留"完整覆盖同一 index 区块"的臂，再做奇偶切分。

动机（`A407`）：场景 2/3 的臂篇数不一致（240 / 41 / 1–199 稀疏），求交后 n 塌到 11–21，
留出集读数不可用。本脚本加 `--lo/--hi`：候选臂必须**覆盖区块内每一个 index**，
选择与测量都限制在该区块 ⇒ A/B 各半，n 可预测（区块 120 ⇒ A=60/B=60）。

**0 calls**。

用法：
  python -X utf8 code/qa_holdout_block.py --scene 2 --lo 1 --hi 120 --kmax 8 --dst results/qa_holdout_block_s2.json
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=2)
    ap.add_argument("--lo", type=int, default=1)
    ap.add_argument("--hi", type=int, default=120)
    ap.add_argument("--kmax", type=int, default=8)
    ap.add_argument("--target", type=int, default=786)
    ap.add_argument("--holdout", default="odd", choices=["odd", "even"])
    ap.add_argument("--dst", default="")
    a = ap.parse_args()
    pref = "s%dc" % a.scene
    block = ["%s%s" % (pref, str(i).zfill(2)) for i in range(a.lo, a.hi + 1)]
    need = set(block)
    prov = {x["tag"]: x for x in json.load(
        open(os.path.join(ROOT, "results", "qa_provenance_s%d.json" % a.scene),
             encoding="utf-8"))["rows"]}

    arms, dropped = {}, 0
    for tag in sorted(os.listdir(POOL)):
        d = os.path.join(POOL, tag)
        if not tag.startswith("a_") or not os.path.isdir(d) or SKIP.search(tag):
            continue
        have = {f[:-3] for f in os.listdir(d) if f.endswith(".md") and re.match(r"%s\d+$" % pref, f[:-3])}
        if not need <= have:
            dropped += 1
            continue
        items = {}
        for i in block:
            with open(os.path.join(d, i + ".md"), encoding="utf-8-sig") as fh:
                items[i] = gates(fh.read().strip())
        arms[tag] = items
    if not arms:
        print("区块内无完整覆盖的臂")
        return 1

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

    def side(i):
        odd = int(re.sub(r"\D", "", i)) % 2 == 1
        return odd if a.holdout == "odd" else not odd

    def evaluate(sel, want):
        idx = [i for i in block if side(i) == want]
        if not idx:
            return None
        pick = [min([arms[t][i] for t in sel], key=lambda x: abs(x["n"] - a.target)) for i in idx]
        k = len(pick)
        return dict(n_idx=k, strict=sum(1 for x in pick if x["strict"]) / k,
                    win=sum(1 for x in pick if x["win"]) / k,
                    sw=sum(1 for x in pick if x["strict"] and x["win"]) / k,
                    mu=st.mean([x["n"] for x in pick]))

    print("场景 %d ｜区块 %d–%d（%d 篇）｜完整覆盖的臂 %d 个（丢弃 %d）⇒ 独立底稿候选 %d 个\n"
          % (a.scene, a.lo, a.hi, len(block), len(arms), dropped, len(cand)))
    sel, path = [], []
    for step in range(1, a.kmax + 1):
        trial, ev = None, None
        for t in cand:
            if t in sel:
                continue
            e = evaluate(sel + [t], True)
            if e is None:
                continue
            if ev is None or e["sw"] > ev["sw"]:
                trial, ev = t, e
        if trial is None:
            break
        sel.append(trial)
        path.append(dict(k=step, add=trial, **{k: round(v, 4) if isinstance(v, float) else v
                                              for k, v in ev.items()}))
        eb = evaluate(sel, False)
        path[-1]["B_sw"] = round(eb["sw"], 4)
        path[-1]["B_win"] = round(eb["win"], 4)
        path[-1]["B_strict"] = round(eb["strict"], 4)
        print("  k=%-2d +%-24s A：严格 %5.1f%% 落窗 %5.1f%% ∧ %5.1f%% ｜**B：∧ %5.1f%% 落窗 %5.1f%%**（n=%d/%d）"
              % (step, trial[:24], 100 * ev["strict"], 100 * ev["win"], 100 * ev["sw"],
                 100 * eb["sw"], 100 * eb["win"], ev["n_idx"], eb["n_idx"]))
    if not path:
        print("无可选集合")
        return 1
    peak = max(path, key=lambda x: x["sw"])
    chosen = [p["add"] for p in path[: peak["k"]]]
    b = evaluate(chosen, False)
    print("\nA（选）：∧ %.1f%% ｜落窗 %.1f%% ｜严格 %.1f%% ｜n=%d（k=%d）"
          % (100 * peak["sw"], 100 * peak["win"], 100 * peak["strict"], peak["n_idx"], peak["k"]))
    print("**B（测）：∧ %.1f%% ｜落窗 %.1f%% ｜严格 %.1f%% ｜n=%d**"
          % (100 * b["sw"], 100 * b["win"], 100 * b["strict"], b["n_idx"]))
    print("乐观偏差 = **%+.1fpp**" % (100 * (peak["sw"] - b["sw"])))
    print("底稿：%s" % " + ".join(chosen))

    dst = a.dst or "results/qa_holdout_block_s%d.json" % a.scene
    with open(os.path.join(ROOT, dst), "w", encoding="utf-8") as fh:
        json.dump(dict(scene=a.scene, lo=a.lo, hi=a.hi, holdout=a.holdout,
                       n_arms=len(arms), n_cand=len(cand), A=peak, B=b,
                       chosen=chosen, path=path), fh, ensure_ascii=False, indent=1)
    print("→", dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
