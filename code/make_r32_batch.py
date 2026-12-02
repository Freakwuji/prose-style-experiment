# -*- coding: utf-8 -*-
"""R32 · 配对单因子：**只把「每段收口」放宽到「约三分之一段收口」**。

## 为什么是这一轮（自主决策，2026-12-02）
上一轮 R31（只换场景、约束逐字不变）**失败**：4 份 Δ 中位 0.977，仅 1/4 ≤0.885。
→ 「题材/处所词」解释被削弱（E4 的 ρ=+0.741 只在 r26 臂内成立，跨臂不成立）。

真正线索在 `results/prompts_r27/diff.json`：r27 的 8 份样本 Δ 中位 0.845、6/8 达标，
而它与 r26 的 prompt **只差一处**——「每一个自然段的最后一句都不超过八个字」→
「大约三分之一的自然段这样收」。r27 两臂 c/t：c 4/4 达标（0.826/0.840/0.868/0.850）。

但 r27 有一个混杂：那 8 份是 1000–1600 字，r26 是 800 字。
**所以本轮用配对设计把长度钉死**：场景沿用 r26 的 s1–s6，字数同样 800–830，
唯一变量＝收口约束。若 R32 的 Δ 逐场景低于 r26，则「每段收口」是主因；
若仍高，则「长度」或「写作者习惯」才是，R31+R32 合起来就把话讲清楚了。

## 臂
N4c：约束正文＝r26 全份，但【段落怎么收】整块换成 r27 的放宽版（逐字取自 diff.json）。
`--verify` 核对：除该块外，其余与 r26 逐字相同。

用法：
    python code/make_r32_batch.py
    python code/make_r32_batch.py --verify
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R26 = ROOT / "results" / "prompts_r26"
OUT = ROOT / "results" / "prompts_r32"

OLD = ("【段落怎么收】\n"
       "每一个自然段的最后一句都不超过八个字，而且必须是一个动作或者一句对白，\n"
       "不许用景物、不许用意象、不许用判断句收尾。")

NEW = ("【段落怎么收】\n"
       "大约三分之一的自然段这样收：最后一句不超过八个字，是一个动作或者一句对白；\n"
       "其余段落按正常方式收尾，可以用景物、意象或者判断句。不要每一段都用短句收。")

# 计数口径里同步放宽的那句（两段都要能从文本里抠掉，才能做「除此以外逐字相同」的核对）
COUNT_OLD = "一、每个自然段的最后一句（不超过八个字、且必须是动作或对白）单独算一类，叫收口句，"
COUNT_NEW = "一、约三分之一的自然段按「收口句」收尾（不超过八个字、且必须是动作或对白），单独算一类，"

# 与 r26 的 s1–s6 同场景，便于逐场景配对比较
SCENES = [1, 2, 3, 4, 5, 6]


def build(k: int) -> str:
    t = (R26 / f"s{k}n4.txt").read_text(encoding="utf-8-sig")
    if OLD not in t:
        raise SystemExit(f"!! r26 s{k}n4.txt 里找不到要替换的段落收尾块")
    t = t.replace(OLD, NEW)
    # 计数口径里那句「每一个自然段」的说法也要同步放宽，否则自相矛盾
    t = t.replace(COUNT_OLD, COUNT_NEW)
    return t


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                                    # noqa: BLE001
        pass

    if "--verify" in sys.argv:
        ok = 0
        for k in SCENES:
            fp = OUT / f"s{k}n4c.txt"
            if not fp.exists():
                print(f"  !! 缺 {fp.name}")
                continue
            got = re.sub(r"\s+", "", fp.read_text(encoding="utf-8-sig"))
            r26 = re.sub(r"\s+", "", (R26 / f"s{k}n4.txt").read_text(encoding="utf-8-sig"))
            # 把两处「放宽」文本各自抠掉后，应与 r26 逐字相同
            a = r26.replace(re.sub(r"\s+", "", OLD), "").replace(
                re.sub(r"\s+", "", COUNT_OLD), "")
            b = got.replace(re.sub(r"\s+", "", NEW), "").replace(
                re.sub(r"\s+", "", COUNT_NEW), "")
            same = a == b
            ok += same
            if not same:
                print(f"  !! {fp.name} 除收口块外与 r26 不一致")
        print(f"臂一致性：{ok}/{len(SCENES)} 份「除收口块外」与 r26 逐字相同")
        return 0 if ok == len(SCENES) else 2

    OUT.mkdir(parents=True, exist_ok=True)
    for k in SCENES:
        (OUT / f"s{k}n4c.txt").write_text(build(k), encoding="utf-8")
    print(f"{len(SCENES)} 份 N4c prompt（只放宽段落收尾）→ {OUT}")
    print("样本写到 results/samples_r32/，命名 s1n4c.md …，与 r26 s1–s6 逐场景配对")
    return 0


if __name__ == "__main__":
    sys.exit(main())
