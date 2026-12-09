# -*- coding: utf-8 -*-
"""`plans/801`：**留出集检验**——奇数 index 上贪心选底稿、偶数 index 上读数。

与 `qa_subset_sel.py` 完全同一套候选/代表/口径，只多一个 `--holdout` 开关：
  · `--holdout odd`  ⇒ A = 奇数序号（选），B = 偶数序号（测）
  · `--holdout even` ⇒ 反向（A = 偶数，B = 奇数）

**0 calls**。

用法：
  python -X utf8 code/qa_holdout.py --scene 1 --kmax 8 --holdout odd --dst results/qa_holdout_s1.json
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


def numkey(s):
    return int(re.sub(r"\D", "", s))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=1)
    ap.add_argument("--kmax", type=int, default=8)
    ap.add_argument("--target", type=int, default=786)
    ap.add_argument("--min", type=int, default=100)
    ap.add_argument("--holdout", default="odd", choices=["odd", "even"])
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

    cand = sorted(min(c, key=lambda t: abs(mu(t) - a.target)) for c in cl.values())

    def side(i):
        odd = numkey(i) % 2 == 1
        return odd if a.holdout == "odd" else not odd

    def evaluate(sel, want):
        common = None
        for t in sel:
            ks = {i for i in arms[t] if side(i) == want}
            common = ks if common is None else (common & ks)
        if not common:
            return None
        idx = sorted(common, key=numkey)
        pick = [min([arms[t][i] for t in sel], key=lambda x: abs(x["n"] - a.target)) for i in idx]
        k = len(pick)
        return dict(n_idx=k, strict=sum(1 for x in pick if x["strict"]) / k,
                    win=sum(1 for x in pick if x["win"]) / k,
                    sw=sum(1 for x in pick if x["strict"] and x["win"]) / k,
                    mu=st.mean([x["n"] for x in pick]))

    print("场景 %d ｜留出方案：A=%s（选）、B=%s（测）｜候选 %d 个独立底稿\n"
          % (a.scene, "奇数" if a.holdout == "odd" else "偶数",
             "偶数" if a.holdout == "odd" else "奇数", len(cand)))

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
    if not path:
        print("无可选集合")
        return 1
    peak = max(path, key=lambda x: x["sw"])
    chosen = [p["add"] for p in path[: peak["k"]]]
    b = evaluate(chosen, False)
    print("A（选）最优：∧ %.1f%%，k=%d，落窗 %.1f%%，严格 %.1f%%，n=%d"
          % (100 * peak["sw"], peak["k"], 100 * peak["win"], 100 * peak["strict"], peak["n_idx"]))
    if b is None:
        print("B 半无共同 index")
        return 1
    print("**B（测）：∧ %.1f%%，落窗 %.1f%%，严格 %.1f%%，n=%d**"
          % (100 * b["sw"], 100 * b["win"], 100 * b["strict"], b["n_idx"]))
    print("乐观偏差 = A∧ − B∧ = **%+.1fpp**" % (100 * (peak["sw"] - b["sw"])))
    print("底稿：%s" % " + ".join(chosen))

    dst = a.dst or "results/qa_holdout_s%d.json" % a.scene
    with open(os.path.join(ROOT, dst), "w", encoding="utf-8") as fh:
        json.dump(dict(scene=a.scene, holdout=a.holdout, n_cand=len(cand),
                       A=peak, B=b, chosen=chosen, path=path), fh, ensure_ascii=False, indent=1)
    print("→", dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
