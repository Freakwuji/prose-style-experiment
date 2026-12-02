# -*- coding: utf-8 -*-
"""R26 · N4 扩容包：把 N4 臂从 2 份扩到 12 份，供 2B 配对题包使用。

## 为什么需要
2B 的形态是「2 段真 + 1 段旧臂伪作 + 1 段新臂伪作」，12 题就需要**每个臂 12 份互不重复**
的伪作。盘上现有 r7(E) 4 份、r25(N4) 2 份。按现在的节奏（r23/r24/r25 **每轮 2 份**），
凑到 12 份要再跑 5 个生成轮次——**2B 在现有产能下不可达**，这是设计层冲突，不是脚本问题。

本脚本只做**可机械完成的那一半**：把 N4 的约束正文保持不变（臂的定义就是这份约束，
不许我手改一个字），换 12 个新场景，产出 12 份 prompt。
样本（`results/samples_r26/s1n4.txt…s12n4.txt`）由生成方按 prompt 一次成稿写出，
并用 `code/batch.py` 的 `check_ready()`（≥800 字、无占位符、sha256 登记）把关。

## 臂的完整性
约束正文是**逐字复制** r25 的 s1n4.txt（只替换场景那一行）。若哪天有人「顺手改好一点」，
就不是同一个臂了——`--verify` 会核对正文与 r25 是否完全一致。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "results" / "prompts_r25" / "s1n4.txt"
OUT = ROOT / "results" / "prompts_r26"
MARK = "【分句交界处怎么开头】"

# 12 个新场景：同语域（中文科幻 / 工程现实感 / 以两人对话或一次操作为支点），
# 且**不碰** N4 禁用词（灯、光、影、尘、嗡鸣、风扇、闪烁）所指向的装置。
SCENES = [
    "地质所标本间：两个人对着一截岩芯争论，要不要把一个地层的年代往前推两亿年；"
    "推了，所里三个人的论文全作废。",
    "海上钻井平台的值班室：钻头带上来的岩芯里有一排等距的圆孔，值班员和钻井队长"
    "商量是报上去还是照规程封存。",
    "轨道观测舱：宇航员收到一段地面发来的语音，延迟正好等于他妻子去世那一刻；"
    "他和地面调度员讨论这段语音该不该听完。",
    "高原射电阵的控制室：一段脉冲被译出，是一份用两种语言写成的说明书；"
    "年轻研究员和台长争执要不要按说明做第一步。",
    "沙漠气象站：沙丘每年精确移动十二点七米。技术员和司机在站房里对着一张旧航拍图"
    "算这件事已经持续了多少年。",
    "干船坞：老焊工要在一艘永远不会下水的船上焊最后一道缝，那船是给模型用的；"
    "徒弟问他这算不算白干。",
    "植物实验室：两人给一株藤装了神经接口，藤开始对他们吵架的音量有反应；"
    "他们决定把这件事报成什么。",
    "城市地下管廊：检修工在电缆井里摸到一根比这座城还老的水管，水还在流；"
    "他和班长商量要不要关总阀。",
    "极地科考站：站里只剩一台记录仪还能说话，医生要给它做一次「会诊」，"
    "问出另外四个人最后的位置。",
    "计算中心：研究员用一台退役的老机器算一个旧问题，机器坚持它已经回答过；"
    "他和机房管理员一起翻二十年前的纸带。",
    "煤矿井下：煤层中间夹着一层完全光滑的金属板，厚薄均匀；矿工和安检员在"
    "支护下面商量要不要继续掘进。",
    "县城水产市场：卖鱼的在每条鱼身上装了记步器，因为水库里出了说不清的事；"
    "他和来查秤的市场管理员一起看数据。",
]

HEAD = ("写一段约 1200 字的中文科幻小说片段。一次成稿，不要先写草稿再改。\n\n"
        "场景：{scene}\n\n")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                                    # noqa: BLE001
        pass
    raw = SRC.read_text(encoding="utf-8-sig")
    i = raw.index(MARK)
    body = raw[i:].rstrip() + "\n"

    if "--verify" in sys.argv:
        ok = 0
        for k in range(1, len(SCENES) + 1):
            fp = OUT / f"s{k}n4.txt"
            if not fp.exists():
                continue
            t = fp.read_text(encoding="utf-8-sig")
            same = t[t.index(MARK):].rstrip() + "\n" == body
            ok += same
            if not same:
                print(f"  !! s{k}n4.txt 的约束正文与 r25 不一致（臂被改了）")
        print(f"臂一致性：{ok}/{len(SCENES)} 份约束正文与 r25 逐字相同")
        return 0 if ok == len(SCENES) else 2

    OUT.mkdir(parents=True, exist_ok=True)
    for k, scene in enumerate(SCENES, 1):
        (OUT / f"s{k}n4.txt").write_text(HEAD.format(scene=scene) + body, encoding="utf-8")
    print(f"12 份 N4 prompt（约束正文逐字复制 r25，仅换场景）→ {OUT}")
    print("样本写到 results/samples_r26/，命名 s1n4.txt…s12n4.txt，"
          "随后 python code/run_batch.py samples_r26 \"r26 N4 扩容\"")
    return 0


if __name__ == "__main__":
    sys.exit(main())
