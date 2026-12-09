# -*- coding: utf-8 -*-
"""`plans/760`：**批间波动与交付读数的误差棒**（0 calls 分析工具）。

三件事：
1) 扫全库，找出「同一配方链跑过两次」的臂族 ⇒ 实测批间波动；
2) 对四个场景的最终链尾给 **Wilson 95% CI**；
3) 报两两场景严格率的**可判性**（差值 vs 合池 CI / 两比例 MDE）。

用法：python -X utf8 code/qa_batchvar.py
"""
from __future__ import annotations

import collections
import json
import math
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS          # noqa: E402
import gen_pool_n19 as G          # noqa: E402
from cue_detect import cue_c3     # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
BAND = (39.13, 78.26)


def arm(tag: str, scene: int):
    d = os.path.join(POOL, tag)
    if not os.path.isdir(d):
        return None
    pat = re.compile(r"s%dc.*\.md$" % scene)
    fs = sorted(f for f in os.listdir(d) if pat.match(f))
    if len(fs) < 5:
        return None
    ib = lg = c3 = stc = 0
    o3 = []
    for f in fs:
        t = open(os.path.join(d, f), encoding="utf-8-sig").read().strip()
        v = BS.feat(t)["O3c"]
        o3.append(v)
        n = G.CJK(t)
        c = cue_c3(t)[0]
        ib += 1 if BAND[0] <= v <= BAND[1] else 0
        lg += 1 if 600 <= n <= 900 else 0
        c3 += 1 if c == 0 else 0
        stc += 1 if (600 <= n <= 900 and c == 0 and BAND[0] <= v <= BAND[1]) else 0
    k = len(fs)
    return {"tag": tag, "scene": scene, "n": k, "med": round(st.median(o3), 1),
            "band": round(ib / k, 3), "lengate": round(lg / k, 3),
            "c3": round(c3 / k, 3), "strict": round(stc / k, 3),
            "n_strict": stc}


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def mde_prop(p1: float, p2: float, n1: int, n2: int) -> float:
    return 2.8 * math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)


def main() -> int:
    arms = []
    for tag in sorted(os.listdir(POOL)):
        if not tag.startswith("a_"):
            continue
        for sc in (1, 2, 3, 4):
            r = arm(tag, sc)
            if r:
                arms.append(r)
    print("扫描：%d 个臂-场景组合" % len(arms))

    fam = collections.defaultdict(list)
    for r in arms:
        key = re.sub(r"(_c3b|_c3n|_c3|_rep|_v2|_b2|_r2|_g\d+|_w\d+)$", "", r["tag"])
        fam[(key, r["scene"])].append(r)
    dup = {k: v for k, v in fam.items() if len(v) > 1}
    print("\n== 一、同族臂（同一配方链的多次运行）==")
    deltas = []
    for (key, sc), v in sorted(dup.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        v = sorted(v, key=lambda r: r["tag"])
        tags = " ｜ ".join("%s 严%.1f%% C3=0 %.1f%% 带%.1f%%" % (
            r["tag"].replace(key, "*"), 100 * r["strict"], 100 * r["c3"], 100 * r["band"]) for r in v)
        ds = [abs(v[i + 1]["strict"] - v[i]["strict"]) for i in range(len(v) - 1)]
        dc3 = [abs(v[i + 1]["c3"] - v[i]["c3"]) for i in range(len(v) - 1)]
        deltas.append((key, sc, max(ds), max(dc3), len(v)))
        print(" s%d %-24s %s" % (sc, key, tags))
        print("     ⇒ 严格率最大差 %.1fpp ｜C3=0 最大差 %.1fpp" % (100 * max(ds), 100 * max(dc3)))

    print("\n== 二、四个场景最终链尾的 Wilson 95% CI ==")
    finals = [("a_x4soft_rs_c3", 4), ("a_pairglue_lo_rs_c3", 1), ("a_x3full_rs_c3", 3),
              ("a_x2full_rs_c3b", 2)]
    rows = []
    for tag, sc in finals:
        r = arm(tag, sc)
        if not r:
            print("  （缺）%s" % tag)
            continue
        lo, hi = wilson(r["n_strict"], r["n"])
        rows.append({"scene": sc, "tag": tag, "n": r["n"], "k": r["n_strict"],
                     "strict": r["strict"], "ci": [round(lo, 3), round(hi, 3)],
                     "lengate": r["lengate"], "c3": r["c3"], "band": r["band"]})
        print("  场景 %d ｜%-18s %2d/%2d = %5.1f%% ｜95%%CI [%.1f%%, %.1f%%] ｜长度门 %.1f%% ｜C3=0 %.1f%% ｜带内 %.1f%%"
              % (sc, tag, r["n_strict"], r["n"], 100 * r["strict"], 100 * lo, 100 * hi,
                 100 * r["lengate"], 100 * r["c3"], 100 * r["band"]))

    print("\n== 三、两两可判性（严格率差 vs 两比例 MDE）==")
    pairs = []
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            A, B = rows[i], rows[j]
            d = abs(A["strict"] - B["strict"])
            m = mde_prop(A["strict"], B["strict"], A["n"], B["n"])
            ok = d >= m
            pairs.append({"a": A["scene"], "b": B["scene"], "diff": round(100 * d, 1),
                          "mde": round(100 * m, 1), "decidable": bool(ok)})
            print("  场景 %d vs %d：差 %5.1fpp ｜MDE %5.1fpp ⇒ %s"
                  % (A["scene"], B["scene"], 100 * d, 100 * m, "可判" if ok else "不可判"))

    out = {"arms": len(arms), "dup_families": len(deltas),
           "max_batch_delta_strict": round(100 * max([d[2] for d in deltas] or [0]), 1),
           "max_batch_delta_c3": round(100 * max([d[3] for d in deltas] or [0]), 1),
           "finals": rows, "pairs": pairs}
    p = os.path.join(ROOT, "results", "qa_batchvar.json")
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n→ " + p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
