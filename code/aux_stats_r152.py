# -*- coding: utf-8 -*-
"""辅助侧：R152 离线复算，按比较拆开。

三个比较（左臂固定）：
  A 原 vs 去顶针(dz)   —— 顶针是否是判者偏好的来源
  B 原 vs 中性改写      —— 「任何编辑/润色」是否就能赢（假效应对照）
  C 去顶针 vs 中性改写  —— 两种改写互比，隔离「只是被改过」这件事
因 A/A=100% 默认 A，「左臂在 B 位」的那一半只有一项可赢=右侧的 A：读数=右臂胜。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from scipy.stats import binomtest

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def wilson(k: int, n: int, z: float = 1.96):
    if not n:
        return (0., 1.)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** .5) / d
    return (max(0., c - h), min(1., c + h))


def main() -> None:
    doc = json.loads((ROOT / "results" / "aux_r152.json").read_text(encoding="utf-8"))
    aa = [v["pick"] for v in doc["data"].get("R152AA", {}).values() if isinstance(v, dict)]
    print(f"A/A 同文：A={aa.count('A')}/{len(aa)} = {aa.count('A') / max(len(aa), 1):.0%}")

    rows = {k: v for k, v in doc["data"].get("R152C", {}).items() if isinstance(v, dict)}
    groups = {}
    for k, v in rows.items():
        parts = k.split("|")
        tag, cmp_ = parts[0], parts[1]
        groups.setdefault(cmp_, []).append((tag, v))

    LAB = {"A原_vs_dz": "原版 vs 去顶针", "B原_vs_neu": "原版 vs 中性改写", "C_dz_vs_neu": "去顶针 vs 中性改写"}
    print(f"\n{'比较':22s} {'左臂@A位胜':>12s} {'左臂@B位胜':>12s} {'左臂合计':>10s}  CI")
    for c in ("A原_vs_dz", "B原_vs_neu", "C_dz_vs_neu"):
        vs = groups.get(c, [])
        ab = [v for _, v in vs if v.get("left_is_A") and v.get("pick") in ("A", "B")]
        ba = [v for _, v in vs if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
        wa = sum(1 for v in ab if v["pick"] == "A")
        wb = sum(1 for v in ba if v["pick"] == "B")
        n = len(ab) + len(ba)
        lo, hi = wilson(wa + wb, n)
        print(f"{LAB[c]:22s} {wa:>7}/{len(ab):<4} {wb:>7}/{len(ba):<4} "
              f"{(wa + wb):>4}/{n:<4}={((wa + wb) / n if n else 0):.0%}  [{lo:.0%},{hi:.0%}]")
        # 逐篇
        per = {}
        for tag, v in vs:
            per.setdefault(tag, []).append(v)
        for tag, vv in sorted(per.items()):
            a2 = [v for v in vv if v.get("left_is_A") and v.get("pick") in ("A", "B")]
            b2 = [v for v in vv if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
            x = sum(1 for v in a2 if v["pick"] == "A") + sum(1 for v in b2 if v["pick"] == "B")
            print(f"    └ {tag}: 左臂胜 {x}/{len(a2) + len(b2)}"
                  f"（A位 {sum(1 for v in a2 if v['pick']) and sum(1 for v in a2 if v['pick'] == 'A')}/{len(a2)}）")

    # 关键读数修正：A/A=100% 时，「B 位」是**必须对抗默认**的一侧，
    #   左臂在 B 位胜 = 左臂的内容优势强到能翻掉默认（有信息）；
    #   左臂在 B 位全败 = 没有左臂优势的证据（不是「右臂胜」的证据）。
    # 「A 位」上出现选 B = 默认被内容翻掉，这是**右臂**内容优势的唯一直接证据。
    print("\n内容信号清单（同文默认 100% 选 A，故只有「翻掉默认」的读数才有信息）：")
    tot_flip_left = tot_flip_right = 0
    for c in ("A原_vs_dz", "B原_vs_neu", "C_dz_vs_neu"):
        vs = groups.get(c, [])
        ab = [v for _, v in vs if v.get("left_is_A") and v.get("pick") in ("A", "B")]
        ba = [v for _, v in vs if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
        fl = sum(1 for v in ab if v["pick"] == "B")     # A 位选 B ⇒ 右臂翻掉默认
        fr = sum(1 for v in ba if v["pick"] == "B")     # B 位选 B ⇒ 左臂翻掉默认
        tot_flip_left += fr
        tot_flip_right += fl
        print(f"  {LAB[c]:22s} 右臂翻默认 {fl}/{len(ab)}｜左臂翻默认 {fr}/{len(ba)}")
    print(f"\n合计：右臂翻默认 {tot_flip_right} 次，左臂翻默认 {tot_flip_left} 次"
          f"（零假设下每次翻掉的概率≈0，故任何一次都是内容信号）")


if __name__ == "__main__":
    main()
