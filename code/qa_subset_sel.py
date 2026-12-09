# -*- coding: utf-8 -*-
"""`plans/799`：**底稿子集贪心选择**（`A403` 指出的正解：排序 ≠ 搜索）。

候选 = 该场景的独立底稿（provenance 同源 ≥0.8 归并后，每链取"离目标字数最近"的成员）。
贪心：每步试加一个候选，取「严格∧落窗」最高者；k 上限 `--kmax`。
逐 index 在已选集合里取最接近目标字数者（与 `qa_portfolio_sel.py` 同口径）。

**0 calls**。

用法：python -X utf8 code/qa_subset_sel.py --scene 1 --kmax 10 --src-order strict|mu|greedy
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
    ap.add_argument("--scene", type=int, default=1)
    ap.add_argument("--kmax", type=int, default=10)
    ap.add_argument("--target", type=int, default=786)
    ap.add_argument("--min", type=int, default=100)
    ap.add_argument("--dst", default="")
    a = ap.parse_args()
    pref = "s%dc" % a.scene
    prov = {x["tag"]: x for x in json.load(
        open(os.path.join(ROOT, "results", "qa_provenance_s%d.json" % a.scene),
             encoding="utf-8"))["rows"]}

    arms = {}
    for tag in sorted(os.listdir(POOL)):
        d = os.path.join(POOL, tag)
        if not tag.startswith("a_") or not os.path.isdir(d) or SKIP.search(tag):
            continue
        pat = re.compile(r"%s\d+\.md$" % pref)
        fs = [f for f in os.listdir(d) if pat.match(f)]
        if len(fs) < a.min:
            continue
        items = {}
        for f in fs:
            with open(os.path.join(d, f), encoding="utf-8-sig") as fh:
                items[f[:-3]] = gates(fh.read().strip())
        arms[tag] = items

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

    cand = []
    for c in cl.values():
        best = min(c, key=lambda t: abs(mu(t) - a.target))
        cand.append(best)
    cand.sort()
    print("场景 %d：%d 个生成臂 ⇒ **%d 个独立底稿候选**（代表=离 %d 最近）\n"
          % (a.scene, len(arms), len(cand), a.target))

    def evaluate(sel):
        common = set(arms[sel[0]])
        for t in sel:
            common &= set(arms[t])
        if not common:
            return None
        idx = sorted(common, key=lambda s: int(re.sub(r"\D", "", s)))
        pick = [min([arms[t][i] for t in sel], key=lambda x: abs(x["n"] - a.target)) for i in idx]
        k = len(pick)
        return dict(n_idx=k, strict=sum(1 for x in pick if x["strict"]) / k,
                    win=sum(1 for x in pick if x["win"]) / k,
                    sw=sum(1 for x in pick if x["strict"] and x["win"]) / k,
                    mu=st.mean([x["n"] for x in pick]))

    sel, path = [], []
    best_sw = -1.0
    for step in range(1, a.kmax + 1):
        trial, trial_ev = None, None
        for t in cand:
            if t in sel:
                continue
            ev = evaluate(sel + [t])
            if ev is None:
                continue
            if trial_ev is None or ev["sw"] > trial_ev["sw"]:
                trial, trial_ev = t, ev
        if trial is None:
            break
        sel.append(trial)
        path.append(dict(k=step, add=trial, **{k: round(v, 4) if isinstance(v, float) else v
                                              for k, v in trial_ev.items()}))
        print("k=%-2d +%-28s n=%3d ｜严格 %5.1f%% ｜落窗 %5.1f%% ｜**∧ %5.1f%%** ｜μ %.1f"
              % (step, trial[:28], trial_ev["n_idx"], 100 * trial_ev["strict"],
                 100 * trial_ev["win"], 100 * trial_ev["sw"], trial_ev["mu"]))
        best_sw = max(best_sw, trial_ev["sw"])

    peak = max(path, key=lambda x: x["sw"]) if path else None
    print("\n**贪心最优 ∧ = %.1f%%（k=%s，底稿 = %s）**"
          % (100 * peak["sw"], peak["k"], " + ".join(p["add"] for p in path[: peak["k"]])))
    print("选择自由度：候选 %d × 步数 %d（**样本内选择**，绝对值必然乐观）"
          % (len(cand), len(path)))

    dst = a.dst or "results/qa_subset_sel_s%d.json" % a.scene
    with open(os.path.join(ROOT, dst), "w", encoding="utf-8") as fh:
        json.dump(dict(scene=a.scene, target=a.target, n_cand=len(cand), path=path,
                       peak=peak), fh, ensure_ascii=False, indent=1)
    print("→", dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
