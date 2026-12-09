# -*- coding: utf-8 -*-
"""`plans/774`：**多臂 k 选择落盘**（0 calls）——从 k 个「同 prompt 同 index」的批里逐篇取最接近目标者。

用法：
  python -X utf8 code/qa_kselect_multi.py --arms a_x2full a_x2ext a_x2d3 a_x2d4 --dst a_x2k4 --target 786 --scene 2
"""
from __future__ import annotations

import argparse
import json
import os
import statistics as st
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G          # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
WIN, GATE = (764, 809), (600, 900)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="+", required=True)
    ap.add_argument("--dst", required=True)
    ap.add_argument("--target", type=int, default=786)
    ap.add_argument("--scene", type=int, default=2)
    a = ap.parse_args()

    ds = [os.path.join(POOL, x) for x in a.arms]
    dd = os.path.join(POOL, a.dst)
    os.makedirs(dd, exist_ok=True)
    pref = "s%dc" % a.scene
    names = None
    for d in ds:
        cur = {f[:-3] for f in os.listdir(d) if f.startswith(pref) and f.endswith(".md")}
        names = cur if names is None else (names & cur)
    names = sorted(names or [])
    if not names:
        raise SystemExit("没有共同稿件")

    froms = {x: 0 for x in a.arms}
    lens = []
    for n in names:
        cand = []
        for tag, d in zip(a.arms, ds):
            t = open(os.path.join(d, n + ".md"), encoding="utf-8-sig").read().strip()
            cand.append((tag, t, G.CJK(t)))
        tag, txt, cjk = min(cand, key=lambda x: abs(x[2] - a.target))
        froms[tag] += 1
        lens.append(cjk)
        with open(os.path.join(dd, n + ".md"), "w", encoding="utf-8") as fh:
            fh.write(txt + "\n")
        with open(os.path.join(dd, n + ".md.meta.json"), "w", encoding="utf-8") as fh:
            json.dump({"file": n + ".md", "tag": a.dst, "k": len(a.arms), "arms": a.arms,
                       "picked_from": tag, "target": a.target, "len_picked": cjk,
                       "selected_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800")},
                      fh, ensure_ascii=False, indent=1)
    k = len(lens)
    print("%s：k=%d 选择 %d 篇 ｜μ %.1f ｜σ %.1f ｜长度门 %.1f%% ｜落窗 %.1f%% ｜来源 %s"
          % (a.dst, len(a.arms), k, st.mean(lens), st.pstdev(lens),
             100 * sum(1 for x in lens if GATE[0] <= x <= GATE[1]) / k,
             100 * sum(1 for x in lens if WIN[0] <= x <= WIN[1]) / k, froms))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
