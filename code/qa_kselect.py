# -*- coding: utf-8 -*-
"""`plans/769`：**把 k=2 选择结果落成一个真实臂**（0 calls）。

从两个「同 prompt、同 index」的批里，按 `|字数 − 目标|` 最小者逐篇挑选，写进新臂目录。
选中篇的 `.meta.json` 会记录来源臂与原字数，便于追溯。

用法：
  python -X utf8 code/qa_kselect.py --a a_x2full --b a_x2ext --dst a_x2k2 --target 750 --scene 2
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G          # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--dst", required=True)
    ap.add_argument("--target", type=int, default=750)
    ap.add_argument("--scene", type=int, default=0, help="只处理该场景的稿件；0=全部")
    a = ap.parse_args()

    da, db, dd = (os.path.join(POOL, x) for x in (a.a, a.b, a.dst))
    for p in (da, db):
        if not os.path.isdir(p):
            raise SystemExit("缺臂：%s" % p)
    os.makedirs(dd, exist_ok=True)

    names = sorted(set(os.listdir(da)) & set(os.listdir(db)))
    names = [n for n in names if n.endswith(".md")]
    if a.scene:
        names = [n for n in names if n.startswith("s%dc" % a.scene)]
    if not names:
        raise SystemExit("没有可配对的稿件")

    picked_a = picked_b = 0
    for n in names:
        ta = open(os.path.join(da, n), encoding="utf-8-sig").read().strip()
        tb = open(os.path.join(db, n), encoding="utf-8-sig").read().strip()
        ca, cb = G.CJK(ta), G.CJK(tb)
        src, txt, cjk = (a.a, ta, ca) if abs(ca - a.target) <= abs(cb - a.target) else (a.b, tb, cb)
        picked_a += src == a.a
        picked_b += src == a.b
        with open(os.path.join(dd, n), "w", encoding="utf-8") as fh:
            fh.write(txt + "\n")
        with open(os.path.join(dd, n + ".meta.json"), "w", encoding="utf-8") as fh:
            json.dump({"file": n, "tag": a.dst, "k_select": 2, "from": [a.a, a.b],
                       "picked_from": src, "target": a.target,
                       "len_a": ca, "len_b": cb, "len_picked": cjk,
                       "selected_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800")},
                      fh, ensure_ascii=False, indent=1)
    print("k=2 选择：%d 篇（来自 %s：%d，来自 %s：%d）→ %s"
          % (len(names), a.a, picked_a, a.b, picked_b, dd))
    lens = []
    for n in names:
        lens.append(G.CJK(open(os.path.join(dd, n), encoding="utf-8").read()))
    import statistics as st
    k = len(lens)
    print("字数：μ %.1f ｜σ %.1f ｜中位 %d ｜长度门 %.1f%%"
          % (st.mean(lens), st.pstdev(lens), st.median(lens),
             100 * sum(1 for x in lens if 600 <= x <= 900) / k))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
