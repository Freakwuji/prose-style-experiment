#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R10（第三轮）统计：j 臂 = 自检含字数 + 目标略降（28 字）。

对照：R9 的 g（无自检、目标 32/30）、R6 的 a'（基线）。
预注册 3 条，α=0.05/3=0.0167：
  H-R10a 对话 均句长  j > R9 g（右尾）
  H-R10b 战斗 均句长  j > a'（右尾）
  H-R10c 战斗 句长方差 j > a'（右尾）
主判据：带外轴数（六轴）为主、距离为辅；字数超 1200 单独报。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from stats_batch import load, run  # noqa: E402

R = ROOT / "results"


def main():
    j = load("r10")
    g9 = [s for s in load("r9") if s["arm"] == "g"]
    a6 = [s for s in load("r6") if s["arm"] == "a"]
    both = j + g9 + a6
    specs = [
        ("g", "j", "dialogue", "mean_sent_len", "b>a", "H-R10a 对话 句长（j vs R9 g）"),
        ("a", "j", "combat", "mean_sent_len", "b>a", "H-R10b 战斗 句长"),
        ("a", "j", "combat", "sent_len_cv", "b>a", "H-R10c 战斗 句长方差"),
    ]
    print("=== R10 自检含字数 + 目标 28（12 份）===")
    run("R10：j 臂自检含字数、目标降到 28", both, specs, 0.0167, "stats_r10.json",
        {"note": "对照 R9 g（无自检）与 R6 a'（基线）；判据以带外轴数为主"})
    out = json.loads((R / "stats_r10.json").read_text(encoding="utf-8"))
    for key in ("j/dialogue", "j/combat"):
        c = out["cells"][key]
        print(f"  {key:11s} 距离 {c['mean_distance']:6.4f} 句长 {c['metrics']['mean_sent_len']:6.2f} "
              f"cv {c['metrics']['sent_len_cv']:5.3f} ≤12 {c['metrics']['share_le12']:5.1f} "
              f">35 {c['metrics']['share_gt35']:5.1f} 字数 {c['chars_mean']:6.1f} 超1200 {c['n_over_1200']} "
              f"带外 {c['outside_band'] or '无'}")


if __name__ == "__main__":
    main()
