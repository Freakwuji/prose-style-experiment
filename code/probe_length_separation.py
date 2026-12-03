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


def inband(text: str) -> int | None:
    ax = G.axes(text)
    if not ax:
        return None
    return sum(1 for k in G.ALL_AXES if H_STATS[k]["p10"] <= ax[k] <= H_STATS[k]["p90"])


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
    a = ap.parse_args()

    # 机器样本一次性算完（按汉字数缓存）
    mach = []
    for f in sorted(ROOT.glob("results/samples_*/*.md")):
        t = f.read_text(encoding="utf-8", errors="replace")
        n = len(CJK.findall(t))
        if n < 300:
            continue
        ib = inband(t)
        if ib is None:
            continue
        mach.append({"file": f.name, "n": n, "in": ib})
    print("机器样本 %d 份（≥300 汉字）" % len(mach))

    corps = corpora()
    rnd = random.Random(31)
    rows = []
    print("\n%-6s %5s %6s %6s %6s %6s %6s" % ("长度", "真人n", "机器n", "真人中位", "机器中位", "机器>P90", "AUC"))
    for L in LENGTHS:
        hum = []
        for name, text in corps:
            got = 0
            tries = 0
            while got < a.per // len(corps) and tries < 400:
                tries += 1
                e = excerpt(text, L, rnd)
                if not e:
                    continue
                ib = inband(e)
                if ib is None:
                    continue
                hum.append(ib)
                got += 1
        lo, hi = L * 0.8, L * 1.25
        m = [x["in"] for x in mach if lo <= x["n"] <= hi]
        if not hum or not m:
            print("%-6d （样本不足：真人 %d / 机器 %d）" % (L, len(hum), len(m)))
            continue
        p90 = pct(hum, .90)
        rows.append({"len": L, "n_human": len(hum), "n_machine": len(m),
                     "human_median": st.median(hum), "machine_median": st.median(m),
                     "human_p90": p90, "machine_above_p90": round(100.0 * sum(1 for x in m if x > p90) / len(m), 1),
                     "auc": round(auc(m, hum), 3)})
        print("%-6d %5d %6d %8.1f %8.1f %7.1f%% %6.3f" % (
            L, len(hum), len(m), st.median(hum), st.median(m),
            rows[-1]["machine_above_p90"], rows[-1]["auc"]))

    print("\n读法：AUC 0.5 = 完全分不开；0.7 = 随机挑一份机器、一份真人，七成能挑对。")
    if rows:
        best = max(rows, key=lambda r: r["auc"])
        print("最大分离出现在 %d 字（AUC %.3f）" % (best["len"], best["auc"]))
        if all(r["auc"] < 0.65 for r in rows):
            print("⇒ 所有长度段 AUC 都 < 0.65：**换个长度救不了，这个指标本身分离力弱**")
        elif best["auc"] > 0.75:
            print("⇒ 长度会显著改变分离力，下一轮应当把文本拉到 %d 字以上再判" % best["len"])

    (ROOT / "results" / "length_separation.json").write_text(
        json.dumps({"rows": rows, "n_machine": len(mach)}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print("→ results/length_separation.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
