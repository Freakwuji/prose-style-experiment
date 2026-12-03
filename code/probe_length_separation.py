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


def inband(text: str, with_anad: bool = False) -> int | None:
    ax = G.axes(text)
    if not ax:
        return None
    n = sum(1 for k in G.ALL_AXES if H_STATS[k]["p10"] <= ax[k] <= H_STATS[k]["p90"])
    if with_anad:
        # 第 14 根轴：严格顶针（v3.15-e），单侧上界 3.0
        from probe_anad_strict import rate_strict
        n += 1 if rate_strict(text) <= 3.0 else 0
    return n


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
    ap.add_argument("--with-anad", action="store_true", help="只报 14 轴口径（默认两种都给）")
    a = ap.parse_args()

    # 机器样本一次性算完：13 轴与 14 轴（+严格顶针）两种口径一起算，省一遍全量遍历
    mach = []
    for f in sorted(ROOT.glob("results/samples_*/*.md")):
        t = f.read_text(encoding="utf-8", errors="replace")
        n = len(CJK.findall(t))
        if n < 300:
            continue
        i13 = inband(t, False)
        if i13 is None:
            continue
        mach.append({"file": f.name, "n": n, "in": i13, "in14": inband(t, True)})
    print("机器样本 %d 份（≥300 汉字）" % len(mach))

    corps = corpora()
    rnd = random.Random(31)
    rows = []
    print("\n%-6s %5s %6s %10s %10s %10s" % ("长度", "真人n", "机器n", "13轴分离", "14轴分离", "提升"))
    for L in LENGTHS:
        hum, hum14 = [], []
        for name, text in corps:
            got = 0
            tries = 0
            while got < a.per // len(corps) and tries < 400:
                tries += 1
                e = excerpt(text, L, rnd)
                if not e:
                    continue
                ib = inband(e, False)
                if ib is None:
                    continue
                hum.append(ib)
                hum14.append(inband(e, True))
                got += 1
        lo, hi = L * 0.8, L * 1.25
        m13 = [x["in"] for x in mach if lo <= x["n"] <= hi]
        m14 = [x["in14"] for x in mach if lo <= x["n"] <= hi]
        if not hum or not m13:
            print("%-6d （样本不足：真人 %d / 机器 %d）" % (L, len(hum), len(m13)))
            continue
        s13 = max(auc(m13, hum), 1 - auc(m13, hum))
        s14 = max(auc(m14, hum14), 1 - auc(m14, hum14))
        rows.append({"len": L, "n_human": len(hum), "n_machine": len(m13),
                     "human_median_13": st.median(hum), "machine_median_13": st.median(m13),
                     "human_median_14": st.median(hum14), "machine_median_14": st.median(m14),
                     "sep13": round(s13, 3), "sep14": round(s14, 3),
                     "higher_13": "机器" if auc(m13, hum) > .5 else "真人",
                     "higher_14": "机器" if auc(m14, hum14) > .5 else "真人"})
        print("%-6d %5d %6d %10.3f %10.3f %+10.3f  %s / %s" % (
            L, len(hum), len(m13), s13, s14, s14 - s13,
            rows[-1]["higher_13"], rows[-1]["higher_14"]))

    print("\n读法：分离度 = max(AUC, 1−AUC)，0.5 = 完全分不开。最后两列是「谁分更高」。")
    if rows:
        print("13 轴基线：1000 字 sep=%.3f，670 字 sep=%.3f" % (
            next(r["sep13"] for r in rows if r["len"] == 1000),
            next(r["sep13"] for r in rows if r["len"] == 670)))
        print("加入严格顶针后：1000 字 sep=%.3f，670 字 sep=%.3f" % (
            next(r["sep14"] for r in rows if r["len"] == 1000),
            next(r["sep14"] for r in rows if r["len"] == 670)))

    (ROOT / "results" / "length_separation.json").write_text(
        json.dumps({"rows": rows, "n_machine": len(mach),
                    "note": "sep = max(AUC, 1-AUC)；13 轴 vs 加严格顶针的 14 轴，同批样本同参照"},
                   ensure_ascii=False, indent=1),
        encoding="utf-8")
    print("→ results/length_separation.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
