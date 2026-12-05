"""P25b：筛"同题材"人类样本（`plans/277 §5.7`）。纯本地，0 次 API 调用。

目标：从何夕语料中挑出**现代科技场景**的块，排除民国腔/旧白话，
使人类侧与机器侧（机房/屏幕/当代科幻）在题材与语感上可比。
只做筛选与人工可审的预览，不改任何结论。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from qq_judge_hv import cjk, human_chunks, is_fiction  # noqa: E402

OUT = ROOT / "results" / "qq_human_same_topic.json"

TECH = ["屏幕", "终端", "计算机", "电脑", "程序", "数据", "机房", "实验室", "仪器", "设备",
        "系统", "网络", "算法", "卫星", "飞船", "实验", "电极", "芯片", "键盘", "显示器"]
OLD = ["老爷", "丫鬟", "轿子", "衙门", "民国", "光绪", "宣统", "铜钱", "银元", "袍子",
       "妾", "府上", "请安", "太太", "老爷", "洋车", "戏园", "烟馆"]
BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：",
       "答：", "记者", "编辑部")


def score(t: str) -> tuple[int, int]:
    return sum(t.count(k) for k in TECH), sum(t.count(k) for k in OLD)


def main() -> int:
    raw = human_chunks(800)
    keep, stats = [], []
    for i, x in enumerate(raw):
        if not is_fiction(x):
            continue
        if any(b in x[:300] for b in BAD):
            continue
        tech, old = score(x)
        stats.append({"i": i, "cjk": cjk(x), "tech": tech, "old": old})
        if tech >= 3 and old == 0 and cjk(x) >= 400:
            keep.append({"i": i, "cjk": cjk(x), "tech": tech, "text": x.strip()})
    print("候选块 %d（筛过小说正文 %d），合格（tech>=3 且 old==0 且 >=400字）**%d**"
          % (len(raw), len(stats), len(keep)))
    print("\n前 6 条预览：")
    for k in keep[:6]:
        print("--- [%d] %d字 tech=%d" % (k["i"], k["cjk"], k["tech"]))
        print("   ", re.sub(r"\s+", " ", k["text"])[:150])
    print("\n不合格块里 tech 分布（前 8）：")
    for s in sorted([s for s in stats if s not in [{'i': k['i']} for k in keep]], key=lambda s: -s["tech"])[:8]:
        print("   i=%-4d %-4d字 tech=%-2d old=%d" % (s["i"], s["cjk"], s["tech"], s["old"]))
    OUT.write_text(json.dumps({"n_raw": len(raw), "n_keep": len(keep),
                               "keep": [{"i": k["i"], "cjk": k["cjk"], "tech": k["tech"],
                                         "preview": re.sub(r"\s+", " ", k["text"])[:200]} for k in keep],
                               "note": "plans/277 §5.7 同题材筛选；为准对照准备，未用于任何结论"},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
