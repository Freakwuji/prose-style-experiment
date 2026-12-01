#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R12（第五轮）统计：l 臂 = 分场景区间目标（对话上移）。

对照：R10 的 j（单点目标 28 + 自检）、R6 的 a'（基线）。
预注册 4 条，α=0.05/4=0.0125：
  H-R12a 对话 ≤12 句  l < k（左尾）——对话不再塌向短句
  H-R12b 战斗 cv      l ≥ 0.75（达标判据，仍报 p）
  H-R12c 战斗 >35 句  l < k（左尾）——复现压长句
  H-R12d 对话 均句长  l > k（右尾）——目标区间上移后是否还推得动
另报：带外轴数（主判据）、超 1200 份数。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from stats_batch import load, run  # noqa: E402

R = ROOT / "results"


def main():
    k = load("r12")
    k11 = [s for s in load("r11") if s["arm"] == "k"]
    a6 = [s for s in load("r6") if s["arm"] == "a"]
    both = k + k11 + a6
    specs = [
        ("k", "l", "dialogue", "share_le12", "b<a", "H-R12a 对话 ≤12 句（l vs k）"),
        ("k", "l", "combat", "sent_len_cv", "b>a", "H-R12b 战斗 cv（l vs k）"),
        ("k", "l", "combat", "share_gt35", "b<a", "H-R12c 战斗 >35 句（l vs k）"),
        ("k", "l", "dialogue", "mean_sent_len", "b>a", "H-R12d 对话 句长（l vs k）"),
    ]
    print("=== R12 分场景区间目标（12 份）===")
    run("R12：l 臂分场景区间目标（对话上移到 30–34）+ 自检含字数", both, specs, 0.0125, "stats_r12.json",
        {"note": "对照 R11 k（同配方但对话档偏低）与 R6 a'（基线）；主判据为带外轴数"})
    out = json.loads((R / "stats_r12.json").read_text(encoding="utf-8"))
    for key in ("l/dialogue", "l/combat"):
        c = out["cells"][key]
        print(f"  {key:11s} 距离 {c['mean_distance']:6.4f} 句长 {c['metrics']['mean_sent_len']:6.2f} "
              f"cv {c['metrics']['sent_len_cv']:5.3f} ≤12 {c['metrics']['share_le12']:5.1f} "
              f">35 {c['metrics']['share_gt35']:5.1f} 字数 {c['chars_mean']:6.1f} 超1200 {c['n_over_1200']} "
              f"带外 {c['outside_band'] or '无'}")


if __name__ == "__main__":
    main()
