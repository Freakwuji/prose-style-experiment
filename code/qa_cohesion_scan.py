# -*- coding: utf-8 -*-
"""`plans/787`：**0 calls 筛查——哪一类生成手法能把 `O3c`（句间字符重叠）抬进带内**。

扫 `results/pool_n19/a_*` 全部臂（按场景前缀分组），报 `O3c` 中位 / 带内率 / 长度门 / 落窗 / μ / σ，
按「带内率」降序，用来回答 `A380` 留下的缺口「提高句间衔接的手段是什么」。

用法：
  python -X utf8 code/qa_cohesion_scan.py --scene 1 --min 20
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
HUMAN = {"a_human_pub", "a_human_pub_3a", "a_human_pub_bal", "a_human_pub_guard"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=1)
    ap.add_argument("--min", type=int, default=20, help="最少篇数")
    ap.add_argument("--dst", default="")
    a = ap.parse_args()
    pref = "s%dc" % a.scene
    rows = []
    for tag in sorted(os.listdir(POOL)):
        d = os.path.join(POOL, tag)
        if not tag.startswith("a_") or not os.path.isdir(d):
            continue
        fs = sorted(f for f in os.listdir(d) if re.match(r"%s\d+\.md$" % pref, f))
        if len(fs) < a.min:
            continue
        L, O, C = [], [], []
        for f in fs:
            with open(os.path.join(d, f), encoding="utf-8-sig") as fh:
                t = fh.read().strip()
            L.append(G.CJK(t))
            O.append(BS.feat(t)["O3c"])
            C.append(cue_c3(t)[0])
        n = len(fs)
        rows.append(dict(
            tag=tag, n=n, o3_med=round(st.median(O), 1),
            o3_mu=round(st.mean(O), 1),
            band=round(sum(1 for v in O if BAND[0] <= v <= BAND[1]) / n, 3),
            lo=round(sum(1 for v in O if v < BAND[0]) / n, 3),
            hi=round(sum(1 for v in O if v > BAND[1]) / n, 3),
            mu=round(st.mean(L), 1), sd=round(st.pstdev(L), 1),
            gate=round(sum(1 for x in L if GATE[0] <= x <= GATE[1]) / n, 3),
            win=round(sum(1 for x in L if WIN[0] <= x <= WIN[1]) / n, 3),
            c3=round(sum(1 for v in C if v == 0) / n, 3),
            human=tag in HUMAN,
        ))
    rows.sort(key=lambda r: (-r["band"], -r["o3_med"]))
    print("场景 %d：%d 个臂（n≥%d）｜按带内率降序" % (a.scene, len(rows), a.min))
    print("%-30s %4s ｜%6s ｜%7s ｜%6s ｜%6s ｜%7s ｜%6s ｜%6s" %
          ("tag", "n", "O3c中位", "带内", "低于", "高于", "长度门", "落窗", "μ"))
    for r in rows[:28]:
        print("%-30s %4d ｜%6.1f ｜%6.1f%% ｜%5.1f%% ｜%5.1f%% ｜%6.1f%% ｜%5.1f%% ｜%6.1f%s" %
              (r["tag"][:30], r["n"], r["o3_med"], 100 * r["band"], 100 * r["lo"],
               100 * r["hi"], 100 * r["gate"], 100 * r["win"], r["mu"], "  ←人类" if r["human"] else ""))
    dst = a.dst or "results/qa_cohesion_scan_s%d.json" % a.scene
    with open(os.path.join(ROOT, dst), "w", encoding="utf-8") as fh:
        json.dump(rows, fh, ensure_ascii=False, indent=1)
    print("→", dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
