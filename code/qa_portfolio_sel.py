# -*- coding: utf-8 -*-
"""`plans/788`：**0 calls 组合选择**——把同一场景多个「高严格率配方臂」当**配方组合**，
逐 index 选最接近目标字数者，看能否在**保住严格率**的同时把落窗率抬起来（`v21.49` ⑤）。

用法：
  python -X utf8 code/qa_portfolio_sel.py --scene 1 --target 786 --topn 6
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
MODES = ("strict", "strict_win", "win", "gate", "c3", "band")


def gates(t: str):
    n = G.CJK(t)
    v = BS.feat(t)["O3c"]
    c = cue_c3(t)[0]
    lg, ib, c3 = GATE[0] <= n <= GATE[1], BAND[0] <= v <= BAND[1], c == 0
    return dict(n=n, gate=lg, band=ib, c3=c3, strict=lg and c3 and ib,
                win=WIN[0] <= n <= WIN[1],
                strict_win=lg and c3 and ib and WIN[0] <= n <= WIN[1])


def load(tag: str, pref: str):
    d = os.path.join(POOL, tag)
    out = {}
    for f in os.listdir(d):
        m = re.match(r"(%s\d+)\.md$" % pref, f)
        if m:
            with open(os.path.join(d, f), encoding="utf-8-sig") as fh:
                out[m.group(1)] = fh.read().strip()
    return out


def rates(items, key):
    k = len(items)
    return round(sum(1 for x in items if x[key]) / k, 3) if k else 0.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=1)
    ap.add_argument("--target", type=int, default=786)
    ap.add_argument("--topn", type=int, default=6)
    ap.add_argument("--dst", default="")
    a = ap.parse_args()
    pref = "s%dc" % a.scene

    # 1) 找候选：n≥60 且称之为「配方臂」（排除已被选择的子集臂 _c3/_rs/k 臂）
    cands = []
    for tag in sorted(os.listdir(POOL)):
        d = os.path.join(POOL, tag)
        if not tag.startswith("a_") or not os.path.isdir(d) or tag.startswith("a_human"):
            continue
        if re.search(r"_(c3|rs|rs_c3|k\d|kB)$", tag) or re.search(r"_\d+b?$", "") and "k" in tag:
            pass
        fs = [f for f in os.listdir(d) if re.match(r"%s\d+\.md$" % pref, f)]
        if len(fs) < 60:
            continue
        if re.search(r"_c3$|_rs$|_rs_c3$|k\d+$|kB$", tag):
            continue
        items = {n: gates(t) for n, t in load(tag, pref).items()}
        sr = sum(1 for x in items.values() if x["strict"]) / len(items)
        cands.append((tag, len(items), sr, items))
    cands.sort(key=lambda x: -x[2])
    cands = cands[:a.topn]
    print("场景 %d：组合候选 %d 个（n≥60、排除已选择臂）" % (a.scene, len(cands)))
    for tag, n, sr, _ in cands:
        print("  %-26s n=%3d ｜单臂严格 %5.1f%%" % (tag[:26], n, 100 * sr))

    # 2) 组合选择：逐 index 取最接近 target 者
    common = set(cands[0][3])
    for _, _, _, items in cands[1:]:
        common &= set(items)
    idx = sorted(common, key=lambda s: int(re.sub(r"\D", "", s)))
    print("\n共同 index：%d" % len(idx))
    rows = []
    # 单臂基线
    for tag, n, sr, items in cands:
        sub = [items[i] for i in idx]
        rows.append(dict(kind="single", k=1, tag=tag, **{m: rates(sub, m) for m in MODES},
                         mu=round(st.mean([x["n"] for x in sub]), 1)))
    # 递增组合
    for k in range(2, len(cands) + 1):
        pick = []
        src = {t: 0 for t, _, _, _ in cands[:k]}
        for i in idx:
            best = min(cands[:k], key=lambda c: abs(c[3][i]["n"] - a.target))
            pick.append(best[3][i])
            src[best[0]] += 1
        rows.append(dict(kind="portfolio", k=k, tag="+".join(t for t, _, _, _ in cands[:k]),
                         **{m: rates(pick, m) for m in MODES},
                         mu=round(st.mean([x["n"] for x in pick]), 1),
                         sd=round(st.pstdev([x["n"] for x in pick]), 1), src=src))
    print("\n%-6s %-30s ｜%6s ｜%7s ｜%9s ｜%7s ｜%7s" %
          ("k", "组合（前 k 臂）", "严格", "落窗", "严格∧落窗", "长度门", "C3=0"))
    for r in rows:
        print("%-6s %-30s ｜%5.1f%% ｜%6.1f%% ｜%8.1f%% ｜%6.1f%% ｜%6.1f%%" %
              (r["k"], r["tag"][:30], 100 * r["strict"], 100 * r["win"],
               100 * r["strict_win"], 100 * r["gate"], 100 * r["c3"]))
    dst = a.dst or "results/qa_portfolio_s%d.json" % a.scene
    with open(os.path.join(ROOT, dst), "w", encoding="utf-8") as fh:
        json.dump(dict(scene=a.scene, target=a.target, n_index=len(idx), rows=rows),
                  fh, ensure_ascii=False, indent=1)
    print("→", dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
