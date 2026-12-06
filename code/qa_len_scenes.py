# -*- coding: utf-8 -*-
"""`plans/433` 读数：长度杠杆在 s2/s3 上是否复现（对照臂不新跑）。零额外调用。

对比：新臂 a_lenG_s2_1800 / a_lenH_s3_1800 vs 对照 a_p17_s2_base / a_p18_s3_base（题干 1200）
用法：python -X utf8 code/qa_len_scenes.py
"""
from __future__ import annotations

import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS              # noqa: E402

POOL = ROOT / "results" / "pool_n19"
LO, HI = 39.13, 78.26
PAIRS = [(2, "a_p17_s2_base", "a_lenG_s2_1800"), (3, "a_p18_s3_base", "a_lenH_s3_1800")]


def cell(tag, scene):
    docs = [BS.feat(f.read_text(encoding="utf-8-sig"))
            for f in sorted((POOL / tag).glob("s%dc*.md" % scene))]
    if not docs:
        return None
    lens = [d["len"] for d in docs]
    return dict(n=len(docs), med=st.median(lens), mean=st.mean(lens),
                gate=sum(1 for l in lens if 600 <= l <= 900),
                clean=sum(1 for d in docs if 600 <= d["len"] <= 900 and d["C3"] == 0),
                strict=sum(1 for d in docs if 600 <= d["len"] <= 900 and d["C3"] == 0
                           and LO <= d["O3c"] <= HI))


def se_prop(k1, n1, k2, n2):
    p1, p2 = k1 / n1, k2 / n2
    return 100 * math.sqrt(max(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2, 1e-18))


def main() -> int:
    agg = {"old": [0, 0, 0, 0], "new": [0, 0, 0, 0]}   # gate, n, strict, n
    segs = []
    print("%-6s %-18s %4s %8s %8s %10s %8s %10s %8s"
          % ("场景", "臂", "n", "中位", "均", "长度门", "干净稿", "严格", ""))
    for scene, old, new in PAIRS:
        a, b = cell(old, scene), cell(new, scene)
        if not a or not b:
            print("s%d 缺格（%s / %s）" % (scene, old, new))
            continue
        for tag, c in ((old + "(1200)", a), (new + "(1800)", b)):
            print("%-6s %-18s %4d %8.1f %8.1f %9.1f%% %7.1f%% %9.1f%%"
                  % ("s%d" % scene, tag, c["n"], c["med"], c["mean"],
                     100 * c["gate"] / c["n"], 100 * c["clean"] / c["n"], 100 * c["strict"] / c["n"]))
        segs.append((scene, a, b))
        agg["old"][0] += a["gate"]; agg["old"][1] += a["n"]
        agg["old"][2] += a["strict"]; agg["old"][3] += a["n"]
        agg["new"][0] += b["gate"]; agg["new"][1] += b["n"]
        agg["new"][2] += b["strict"]; agg["new"][3] += b["n"]
        print("%-6s Δ中位 %+.1f 字，Δ长度门 %+.1fpp，Δ严格 %+.1fpp"
              % ("", b["med"] - a["med"],
                 100 * (b["gate"] / b["n"] - a["gate"] / a["n"]),
                 100 * (b["strict"] / b["n"] - a["strict"] / a["n"])))

    if not segs:
        print("没有可用的格")
        return 1

    og, on = agg["old"][0], agg["old"][1]
    ng, nn = agg["new"][0], agg["new"][1]
    os_, onn = agg["old"][2], agg["old"][3]
    ns, nnn = agg["new"][2], agg["new"][3]
    dg = 100 * (ng / nn - og / on)
    se_g = se_prop(ng, nn, og, on)
    ds = 100 * (ns / nnn - os_ / onn)
    se_s = se_prop(ns, nnn, os_, onn)
    print("\n合并（s2+s3，每臂 %d vs %d 篇）：" % (nn, onn))
    print("  长度门 %.1f%% → %.1f%%，Δ %+.1fpp，SE %.2f，MDE %.2f，z %.2f"
          % (100 * og / on, 100 * ng / nn, dg, se_g, 2.8 * se_g, abs(dg) / se_g))
    print("  严格率 %.1f%% → %.1f%%，Δ %+.1fpp，SE %.2f，MDE %.2f，z %.2f"
          % (100 * os_ / onn, 100 * ns / nnn, ds, se_s, 2.8 * se_s, abs(ds) / se_s))

    med_diffs = [b["med"] - a["med"] for _, a, b in segs]
    print("\nJ1 操纵：各场景 Δ中位 %s，合并均值 %+.1f 字（要求 ≥60 且都为正）⇒ %s"
          % (", ".join("%+.1f" % d for d in med_diffs), st.mean(med_diffs),
             "成立" if (all(d > 0 for d in med_diffs) and st.mean(med_diffs) >= 60) else "**未成立**"))
    print("J2 长度门：Δ %+.1fpp vs MDE %.1f ⇒ %s" % (dg, 2.8 * se_g, "成立" if dg >= 2.8 * se_g else "**未能证明**"))
    print("J3 严格率：Δ %+.1fpp vs MDE %.1f ⇒ %s" % (ds, 2.8 * se_s, "成立" if ds >= 2.8 * se_s else "**未能证明**"))
    signs = [b["gate"] / b["n"] - a["gate"] / a["n"] for _, a, b in segs]
    print("J4 一致性：各场景 Δ长度门 %s ⇒ %s"
          % (", ".join("%+.1fpp" % (100 * s) for s in signs),
             "成立" if all(s > 0 for s in signs) else "**未成立**"))
    print("\n注：对照臂是 2026-12-05 的另批生成 ⇒ 批次漂移混在效应里；合并口径按文档独立，z 为乐观上界。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
