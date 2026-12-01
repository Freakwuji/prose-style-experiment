#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R9（第二轮）统计：g 臂独立复现 + i 臂自检。

18 份 = g-对话 6 + g-战斗 6（提示词与 R8 逐字相同，新样本）+ i-对话 6（g 目标 + 交稿前自检）。
对照：R6 的 a'（基线）、R8 的 g（同词上一批，用来看批间漂移）。
预注册 3 条，α=0.05/3=0.0167：
  H-R9a 对话 ≤12 句  g9 < a'（左尾）——削减复现
  H-R9b 战斗 ≤12 句  g9 < a'（左尾）——削减复现
  H-R9c 对话 均句长  i > g9（右尾）——自检能否补上那 5–7 字的欠冲
带外轴数是否仍为 0 作为"复现"的判据（不参与置换检验，单独报）。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from stats_batch import load, run  # noqa: E402

R = ROOT / "results"


def main():
    s9 = load("r9")
    a6 = [s for s in load("r6") if s["arm"] == "a"]
    both = s9 + a6
    specs = [
        ("a", "g", "dialogue", "share_le12", "b<a", "H-R9a 对话 ≤12 句"),
        ("a", "g", "combat", "share_le12", "b<a", "H-R9b 战斗 ≤12 句"),
        ("g", "i", "dialogue", "mean_sent_len", "b>a", "H-R9c 自检 vs 无自检（句长）"),
    ]
    print("=== R9 复现 + 自检（18 份；对照 a' 复用 R6）===")
    run("R9：g 臂独立复现（12）+ i 臂自检（6）", both, specs, 0.0167, "stats_r9.json",
        {"note": "g 提示词与 R8 逐字相同；对照 a' 复用 R6；带外轴数单独作为复现判据"})
    out = json.loads((R / "stats_r9.json").read_text(encoding="utf-8"))
    s8 = json.loads((R / "stats_r8.json").read_text(encoding="utf-8"))
    print("\n批间漂移（同一提示词，R8 vs R9）：")
    for key in ("g/dialogue", "g/combat"):
        a, b = s8["cells"][key]["metrics"], out["cells"][key]["metrics"]
        print(f"  {key:11s} 句长 {a['mean_sent_len']:6.2f} → {b['mean_sent_len']:6.2f}   "
              f"cv {a['sent_len_cv']:.3f} → {b['sent_len_cv']:.3f}   "
              f"≤12 {a['share_le12']:5.1f} → {b['share_le12']:5.1f}   "
              f">35 {a['share_gt35']:5.1f} → {b['share_gt35']:5.1f}   "
              f"带外 {len(s8['cells'][key]['outside_band'])} → {len(out['cells'][key]['outside_band'])}")
    for key in ("g/dialogue", "g/combat", "i/dialogue"):
        c = out["cells"].get(key)
        if c:
            print(f"  {key:11s} 距离 {c['mean_distance']:6.4f} 带外 {c['outside_band'] or '无'}")


if __name__ == "__main__":
    main()
