#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R8 统计：目标校准批次（18 份 = g-对话 6 + g-战斗 6 + h-战斗 6）。

对照复用 R6 的 a'（对话 6 与战斗 6，同一提示词），非同批随机化 —— 与 R7 同一处理，证据等级低于同批对照。
预注册 4 条，α=0.05/4=0.0125：
  H-R8a 对话 ≤12 句   g < a'（左尾）
  H-R8b 战斗 句长方差 g > a'（右尾）——目标是别把 cv 压平
  H-R8c 战斗 均句长   g > a'（右尾）——目标写高后是否真的推起来
  H-R8d 战斗 句长方差 h > g（右尾）——消融：只给"长短交替"、不给均值，cv 是否更保得住
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from stats_batch import load, run  # noqa: E402

R = ROOT / "results"


def main():
    g = load("r8")
    a6 = [s for s in load("r6") if s["arm"] == "a"]
    both = g + a6
    specs = [
        ("a", "g", "dialogue", "share_le12", "b<a", "H-R8a 对话 ≤12 句"),
        ("a", "g", "combat", "sent_len_cv", "b>a", "H-R8b 战斗 句长方差"),
        ("a", "g", "combat", "mean_sent_len", "b>a", "H-R8c 战斗 均句长"),
        ("g", "h", "combat", "sent_len_cv", "b>a", "H-R8d 战斗 cv（h vs g 消融）"),
    ]
    print("=== R8 目标校准（18 份；对照 a' 复用 R6）===")
    run("R8：目标写高 + cv 显式约束（g）；消融 h 只给长短交替", both, specs, 0.0125,
        "stats_r8.json", {"note": "对照 a' 复用 R6，非同批随机化；h 臂只出现在战斗场景"})
    out = json.loads((R / "stats_r8.json").read_text(encoding="utf-8"))
    for k, c in out["cells"].items():
        pass
    print("\n关键读数：")
    for key in ("g/dialogue", "g/combat", "h/combat"):
        c = out["cells"].get(key)
        if c:
            print(f"  {key:11s} 距离 {c['mean_distance']:6.4f} 句长 {c['metrics']['mean_sent_len']:6.2f} "
                  f"cv {c['metrics']['sent_len_cv']:5.3f} ≤12 {c['metrics']['share_le12']:5.1f} "
                  f">35 {c['metrics']['share_gt35']:5.1f} 带外 {c['outside_band'] or '无'}")


if __name__ == "__main__":
    main()
