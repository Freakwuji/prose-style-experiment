# -*- coding: utf-8 -*-
"""1a 判定台：同一参考池、同一 Delta，给出「按样本」与「按臂聚合」两套口径的判定表。

## 为什么需要它
R31/R32/R33/R34 四轮下来，单份 Δ 在 0.87–1.20 之间大幅摆动，而操纵任何单因子
（场景、段落收口、长度）都不能稳定把它压到 0.885 以下；反过来，把同一臂的样本文本
拼起来算 Δ 却是稳定的（`probe_pooled.py`：r33 拼后 0.845、r26 拼后 0.917、r27 拼后 0.753）。
→ 单份 Δ 的可比性被「他偏偏写了这些词」这件偶然性主导；臂聚合值才配得上臂级判断。

本脚本只算数、不改判据。改不改 1a 的口径由用户裁决（plans/31 §6.6）。

用法：
    python code/arm_gate.py
    python code/arm_gate.py samples_r33 samples_r34        # 合并指定目录当一条臂
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import run_batch as RB  # noqa: E402
from batch import delta, n_chars  # noqa: E402

V, MU, SD = RB.profile()
THRESH = 0.885
MIN_OK = 5          # 1a 原文：≥5 份样本达标

# 臂 → 样本目录（同一臂可以跨目录，由题包逐字一致保证臂身份）
ARMS: dict[str, list[str]] = {
    "r23": ["samples_r23"],
    "r24": ["samples_r24"],
    "r25": ["samples_r25"],
    "r26(N4)": ["samples_r26"],
    "r27": ["samples_r27"],
    "r28": ["samples_r28"],
    "r29": ["samples_r29"],
    "r31(N4L)": ["samples_r31"],
    "r32(N4c)": ["samples_r32"],
    "r33+r34(N4c长)": ["samples_r33", "samples_r34"],
    "r36+r38(N6词频)": ["samples_r36", "samples_r38"],
    "r39(N6盲写)": ["samples_r39"],
    "r41(N6规则盲写)": ["samples_r41"],
    "r46+r51(N7分散度)": ["samples_r46", "samples_r51"],
    "r58(N8保形先行)": ["samples_r58"],
    "r71(N9语气补位)": ["samples_r71"],
    "r76(N10长句补位)": ["samples_r76"],
}


def samples(dirs: list[str]) -> list[tuple[str, str]]:
    out = []
    for d in dirs:
        for p in sorted((ROOT / "results" / d).glob("*.md")):
            out.append((f"{d}/{p.name}", p.read_text(encoding="utf-8-sig")))
    return out


def main() -> int:
    if len(sys.argv) > 1:
        ARMS.clear()
        ARMS["+".join(sys.argv[1:])] = list(sys.argv[1:])

    print(f"1a 阈值 Δ ≤{THRESH}；按样本口径要求 ≥{MIN_OK} 份达标")
    print(f"{'臂':16s} {'n':>3s} {'单份中位':>9s} {'达标':>6s} "
          f"{'聚合Δ':>7s} {'汉字':>6s}  按样本 | 按臂聚合")
    rows = []
    for arm, dirs in ARMS.items():
        items = samples(dirs)
        if not items:
            continue
        vals = [(n, delta(t, V, MU, SD), n_chars(t)) for n, t in items]
        ok = sum(1 for _, v, _ in vals if v <= THRESH)
        pooled = delta("\n\n".join(t for _, t in items), V, MU, SD)
        med = st.median([v for _, v, _ in vals])
        per_sample = "PASS" if ok >= MIN_OK else "FAIL"
        per_arm = "PASS" if pooled <= THRESH else "FAIL"
        rows.append((arm, len(vals), med, ok, pooled, per_arm))
        print(f"{arm:16s} {len(vals):3d} {med:9.3f} {ok:3d}/{len(vals):<2d} "
              f"{pooled:7.3f} {sum(c for _, _, c in vals):6d}  "
              f"{per_sample}   | {per_arm}")

    print("\n摘要：")
    print(f"  按样本口径（现行）通过的臂："
          f"{[r[0] for r in rows if r[3] >= MIN_OK] or '无'}")
    print(f"  按臂聚合口径通过的臂：{[r[0] for r in rows if r[5] == 'PASS'] or '无'}")
    print("  注：单份 Δ 与聚合 Δ 的差 = 短文本词频抖动；两条口径不可混用同一句话里。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
