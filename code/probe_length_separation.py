# -*- coding: utf-8 -*-
"""H 带的分离力随篇幅怎么变？（AUC 曲线）

## 问题
`plans/71` 证明在 670 字上「在带根数」分不开机器与真人（机器落在真人第 27–89 百分位）。
那么是**长度不够**，还是**这个指标根本没有分离力**？答案决定下一轮该拉长文本还是换指标。

## 做法
- 真人侧：从四作者语料抽节选，长度段 L ∈ {450, 670, 1000, 1500}，每段 100 个；
- 机器侧：`results/samples_*/*.md` 全部（854 份，≥300 汉字），按汉字数分入最近的 L 段；
- 指标：H 带在带根数（13 轴）。
- 读数：**AUC = P(随机机器样本的在带根数 > 随机真人节选)**。0.5 = 无分离，1.0 = 完全分开。
  附各长度段的机器/真人中位数与「机器 > 真人 P90」的比例。

用法：python -X utf8 code/probe_length_separation.py [--per 100]
输出：results/length_separation.json
"""
from __future__ import annotations

import argparse
import json
import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G      # noqa: E402
from probe_h_excerpt import corpora, excerpt   # noqa: E402

CJK = G.CJK
GATE = json.loads((ROOT / "results" / "gate.json").read_text(encoding="utf-8"))
H_STATS = GATE["bands"]["H"]["stats"]
LENGTHS = [450, 670, 1000, 1500]


def inband(text: str, axis: str = "strict") -> int | None:
    """13 轴在带根数；axis 指定第 14 根用哪种顶针口径（strict / word / wide / none）。"""
    ax = G.axes(text)
    if not ax:
        return None
    n = sum(1 for k in G.ALL_AXES if H_STATS[k]["p10"] <= ax[k] <= H_STATS[k]["p90"])
    if axis == "none":
        return n
    if axis == "strict":
        from probe_anad_strict import rate_strict
        v = rate_strict(text)
    elif axis == "word":
        from probe_anad_vf import rate_vf
        v = rate_vf(text)
    elif axis == "wide":
        from probe_defects import rate_of_text
        v = rate_of_text(text)
    else:
        raise SystemExit("未知口径 %s" % axis)
    return n + (1 if v <= 3.0 else 0)


def auc(pos, neg) -> float:
    """P(pos > neg) + 0.5·P(=)，Mann-Whitney 口径。"""
    if not pos or not neg:
        return float("nan")
    win = 0.0
    for x in pos:
        for y in neg:
            win += 1.0 if x > y else (0.5 if x == y else 0.0)
    return win / (len(pos) * len(neg))


def pct(vals, q):
    v = sorted(vals)
    k = (len(v) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per", type=int, default=100)
    ap.add_argument("--axis", default="all", choices=["all", "none", "strict", "word", "wide"],
                    help="第 14 根轴用哪种顶针口径；all = 同时报 13 轴 / 严格 / 词级")
    a = ap.parse_args()
    variants = ["none", "strict", "word"] if a.axis == "all" else ["none", a.axis]

    # 机器样本一次性算完：多种口径一起算，省一遍全量遍历
    mach = []
    for f in sorted(ROOT.glob("results/samples_*/*.md")):
        t = f.read_text(encoding="utf-8", errors="replace")
        n = len(CJK.findall(t))
        if n < 300:
            continue
        base = inband(t, "none")
        if base is None:
            continue
        row = {"file": f.name, "n": n}
        for v in variants:
            row[v] = inband(t, v)
        mach.append(row)
    print("机器样本 %d 份（≥300 汉字）；口径 %s" % (len(mach), "/".join(variants)))

    corps = corpora()
    rnd = random.Random(31)
    rows = []
    print("\n%-6s %5s %6s %s" % ("长度", "真人n", "机器n",
                                 "  ".join("%8s" % v for v in variants)))
    for L in LENGTHS:
        hum = {v: [] for v in variants}
        for name, text in corps:
            got = 0
            tries = 0
            while got < a.per // len(corps) and tries < 400:
                tries += 1
                e = excerpt(text, L, rnd)
                if not e:
                    continue
                vals = {v: inband(e, v) for v in variants}
                if any(x is None for x in vals.values()):
                    continue
                for v in variants:
                    hum[v].append(vals[v])
                got += 1
        lo, hi = L * 0.8, L * 1.25
        sel = [x for x in mach if lo <= x["n"] <= hi]
        if not sel or not hum["none"]:
            print("%-6d （样本不足：真人 %d / 机器 %d）" % (L, len(hum["none"]), len(sel)))
            continue
        rec = {"len": L, "n_human": len(hum["none"]), "n_machine": len(sel)}
        cells = []
        for v in variants:
            m = [x[v] for x in sel]
            s = max(auc(m, hum[v]), 1 - auc(m, hum[v]))
            rec["sep_" + v] = round(s, 3)
            rec["higher_" + v] = "机器" if auc(m, hum[v]) > .5 else "真人"
            cells.append("%8.3f" % s)
        rows.append(rec)
        print("%-6d %5d %6d %s" % (L, len(hum["none"]), len(sel), "  ".join(cells)))

    print("\n读法：分离度 = max(AUC, 1−AUC)；0.5 = 分不开。")
    for L in (670, 1000):
        rec = next((r for r in rows if r["len"] == L), None)
        if rec:
            print("  %d 字：" % L + "；".join(
                "%s %.3f（%s更高）" % (v, rec["sep_" + v], rec["higher_" + v]) for v in variants))

    (ROOT / "results" / "length_separation.json").write_text(
        json.dumps({"rows": rows, "n_machine": len(mach), "variants": variants,
                    "note": "sep = max(AUC, 1-AUC)；第 14 根轴分别用 none/strict/word 三种口径"},
                   ensure_ascii=False, indent=1),
        encoding="utf-8")
    print("→ results/length_separation.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
