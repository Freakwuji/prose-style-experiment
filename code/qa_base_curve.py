# -*- coding: utf-8 -*-
"""`plans/797`：**独立底稿数曲线**——按 `A398` 的推论，把"落窗率"当作"独立底稿数 k"的函数来测。

做法：① 用 `qa_provenance` 的同源关系把该场景的臂聚成"独立底稿"；
② 每个底稿取严格率最高的代表；
③ 按代表严格率降序，逐个加入组合（逐 index 选最接近目标字数者）；
④ 报 严格 / 落窗 / 严格∧落窗 / μ 随 k 的曲线。

**0 calls**（只用库里已有稿件）。

用法：python -X utf8 code/qa_base_curve.py --scene 1 --topk 12 --target 786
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


def gates(t: str):
    n = G.CJK(t)
    v = BS.feat(t)["O3c"]
    c = cue_c3(t)[0]
    lg, ib, c3 = GATE[0] <= n <= GATE[1], BAND[0] <= v <= BAND[1], c == 0
    return dict(n=n, strict=lg and c3 and ib, win=WIN[0] <= n <= WIN[1])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=1)
    ap.add_argument("--topk", type=int, default=12)
    ap.add_argument("--target", type=int, default=786)
    ap.add_argument("--min", type=int, default=100)
    ap.add_argument("--order", default="strict", choices=["strict", "mu"])
    ap.add_argument("--dst", default="")
    a = ap.parse_args()
    pref = "s%dc" % a.scene

    prov_path = os.path.join(ROOT, "results", "qa_provenance_s%d.json" % a.scene)
    prov = {x["tag"]: x for x in json.load(open(prov_path, encoding="utf-8"))["rows"]}

    # 1) 载入候选臂（排除修稿/选择/重采样/人类）
    arms = {}
    for tag in sorted(os.listdir(POOL)):
        d = os.path.join(POOL, tag)
        if not tag.startswith("a_") or not os.path.isdir(d) or SKIP.search(tag):
            continue
        fs = [f for f in os.listdir(d) if re.match(r"%s\d+\.md$" % pref, f)]
        if len(fs) < a.min:
            continue
        items = {}
        for f in fs:
            with open(os.path.join(d, f), encoding="utf-8-sig") as fh:
                items[f[:-3]] = gates(fh.read().strip())
        arms[tag] = items

    # 2) 同源聚类（union-find，按 provenance 的 src/src_frac>=0.8）
    parent = {t: t for t in arms}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x, y):
        rx, ry = find(x), find(y)
        if rx != ry:
            parent[rx] = ry

    for t in arms:
        p = prov.get(t)
        if p and p.get("src") in arms and p.get("src_frac", 0) >= 0.8:
            union(t, p["src"])
    clusters = {}
    for t in arms:
        clusters.setdefault(find(t), []).append(t)

    def sr(t):
        v = list(arms[t].values())
        return sum(1 for x in v if x["strict"]) / len(v)

    def mu(t):
        return st.mean([x["n"] for x in arms[t].values()])

    reps = []
    for c in clusters.values():
        if a.order == "mu":
            # 取离目标字数最近的成员做代表（`plans/797` 的 A402：按严格率排会漏掉右尾底稿）
            best = min(c, key=lambda t: abs(mu(t) - a.target))
        else:
            best = max(c, key=sr)
        reps.append((best, sr(best), len(c)))
    if a.order == "mu":
        reps.sort(key=lambda x: abs(mu(x[0]) - a.target))
    else:
        reps.sort(key=lambda x: -x[1])
    print("场景 %d（排序=%s）：%d 个生成臂 ⇒ **%d 个独立底稿**（同源按 provenance ≥0.8 归并）\n" %
          (a.scene, a.order, len(arms), len(reps)))
    print("%-3s %-26s %4s ｜%5s ｜%6s ｜%5s ｜%5s ｜%6s" %
          ("k", "新加入的底稿", "n", "链长", "严格", "落窗", "严格∧落窗", "μ"))
    sel, rows = [], []
    for best, s0, clen in reps[: a.topk]:
        if best in sel:
            continue
        sel.append(best)
        common = set(arms[sel[0]])
        for t in sel:
            common &= set(arms[t])
        if not common:
            print("  %-24s 无共同 index，跳过" % best)
            continue
        idx = sorted(common, key=lambda s: int(re.sub(r"\D", "", s)))
        pick = [min([arms[t][i] for t in sel], key=lambda x: abs(x["n"] - a.target)) for i in idx]
        k = len(pick)
        row = dict(k=len(sel), add=best, n_idx=k, chain=clen,
                   strict=round(sum(1 for x in pick if x["strict"]) / k, 3),
                   win=round(sum(1 for x in pick if x["win"]) / k, 3),
                   sw=round(sum(1 for x in pick if x["strict"] and x["win"]) / k, 3),
                   mu=round(st.mean([x["n"] for x in pick]), 1))
        rows.append(row)
        print("%-3d %-26s %4d ｜%5d ｜%5.1f%% ｜%5.1f%% ｜%5.1f%% ｜%6.1f" %
              (row["k"], best[:26], row["n_idx"], clen,
               100 * row["strict"], 100 * row["win"], 100 * row["sw"], row["mu"]))

    dst = a.dst or "results/qa_base_curve_s%d.json" % a.scene
    with open(os.path.join(ROOT, dst), "w", encoding="utf-8") as fh:
        json.dump(dict(scene=a.scene, target=a.target, order=a.order, rows=rows), fh,
                  ensure_ascii=False, indent=1)
    print("\n→", dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
