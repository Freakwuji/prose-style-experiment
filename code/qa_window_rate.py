# -*- coding: utf-8 -*-
"""`plans/772`：**落窗率**（`764 ≤ 字数 ≤ 809`，即"800 字"投稿窗口）的全面读数（0 calls）。

落窗率是最后一个没被 k=2 处理过的指标：它比长度门窄得多（窗口 46 字 vs 300 字），
因此对 σ 更敏感（`A343`：窗口越窄，σ 决定力越强）。
本工具对每个臂算：μ/σ/长度门/落窗率，并对「k=2 选择」同时给出实测（若已有 k=2 臂）与模拟（用对偶批）。

用法：python -X utf8 code/qa_window_rate.py [--scene 0] [--limit 30]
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

import gen_pool_n19 as G          # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
WIN = (764, 809)
GATE = (600, 900)


def rate(vals, lo, hi):
    return sum(1 for x in vals if lo <= x <= hi) / len(vals)


def lens(tag, scene):
    d = os.path.join(POOL, tag)
    if not os.path.isdir(d):
        return {}
    pat = re.compile(r"(s%dc\d+)\.md$" % scene)
    out = {}
    for f in os.listdir(d):
        m = pat.match(f)
        if m:
            out[m.group(1)] = G.CJK(open(os.path.join(d, f), encoding="utf-8-sig").read().strip())
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=0)
    ap.add_argument("--limit", type=int, default=30)
    a = ap.parse_args()
    scenes = [a.scene] if a.scene else [1, 2, 3, 4]
    rows = []
    for tag in sorted(os.listdir(POOL)):
        if not tag.startswith("a_"):
            continue
        for sc in scenes:
            L = lens(tag, sc)
            if len(L) < 10:
                continue
            v = list(L.values())
            rows.append({"tag": tag, "scene": sc, "n": len(v),
                         "mu": round(st.mean(v), 1), "sd": round(st.pstdev(v), 1),
                         "gate": round(rate(v, *GATE), 3),
                         "win": round(rate(v, *WIN), 3)})
    rows.sort(key=lambda r: (r["scene"], -r["win"]))
    print("== 落窗率（764–809）排行榜 ==")
    print("%-30s s%d n%3d ｜μ %6.1f ｜σ %5.1f ｜长度门 %5.1f%% ｜落窗 %5.1f%%"
          % ("臂", 0, 0, 0, 0, 0, 0))
    for r in rows[:a.limit]:
        print("%-30s s%d n%3d ｜μ %6.1f ｜σ %5.1f ｜%5.1f%% ｜**%5.1f%%**"
              % (r["tag"][:30], r["scene"], r["n"], r["mu"], r["sd"],
                 100 * r["gate"], 100 * r["win"]))
    print("\n== 按场景：落窗率中位 / 最高 ==")
    for sc in scenes:
        sub = [r for r in rows if r["scene"] == sc]
        if sub:
            print(" 场景 %d：%d 臂 ｜中位 %5.1f%% ｜最高 %5.1f%%（%s）｜σ 中位 %.1f"
                  % (sc, len(sub), 100 * st.median([r["win"] for r in sub]),
                     100 * sub[0]["win"], sub[0]["tag"], st.median([r["sd"] for r in sub])))
    p = os.path.join(ROOT, "results", "qa_window_rate.json")
    json.dump(rows, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n→ " + p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
