# -*- coding: utf-8 -*-
"""R31 · 单因子实验：**N4 约束逐字不变，只换场景（低处所性）**。

## 为什么要这一轮（自主决策，2026-12-02）
r26 的 12 份 N4 样本 12/12 过机检，但 1a 判据 0/12（Δ 中位 0.979 > 0.885）。
本轮先做了四个零成本诊断（`code/round_e1e2.py`、`round_e3.py`、`round_e4.py`）：

- E1 长度分层（精确留一法，n=1342）：作者自己 ≤830 字的窗口 Δ 中位 **0.764**，
  831–1100 为 0.723，>1100 为 0.748 → **长度不解释** r26 的 0/12，且 800 字量级 Δ≤0.885 可达。
- E2/E3 维度分解：r26 的 Δ 是**弥散**的（剔掉「，」只降 0.05，仍不过）；
  r27 反而由单维「。」驱动（剔掉就 0.880→0.773）。→ 没有单字的开关。
- E4 逐份相关（n=12）：**Spearman(Δ, 方位词里/上/中/下 密度) = +0.741**，
  而 Spearman(Δ, 逗号每句) = +0.161。参考池 20.0/千字，r26 为 28.9–46.4（1.4–2.3×）。

→ 结论：Δ 卡的不是「文笔」，而是**场景的处所性**（我的 12 个场景都发生在具体处所里）。
→ 决策：这一轮**不动约束**（改了就不是同一个 N4 臂），只换 4 个**低处所性**场景，
   看 Δ 是否回落。单因子、可比、可证伪。

## 臂的完整性（最重要的一条）
约束正文仍然**逐字复制** `results/prompts_r25/s1n4.txt` 的 MARK 之后部分 + `COUNT_NOTE`。
`--verify` 会把本臂的约束正文与 r26 的 **逐字比对**（去空白后相同）。
→ 本臂命名为 **N4L**（N4 + Low-locative scenes），**是独立臂**：
  它的样本**不进** r26 的 1a 分母，也不与 r26 混池统计。混臂是本项目明令禁止的。

用法：
    python code/make_r31_batch.py            # 生成 4 份 prompt
    python code/make_r31_batch.py --verify   # 核对约束正文与 r26 逐字一致
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "results" / "prompts_r25" / "s1n4.txt"      # 与 r26 同源，保证同臂
R26 = ROOT / "results" / "prompts_r26"                   # 用来核对
OUT = ROOT / "results" / "prompts_r31"
MARK = "【分句交界处怎么开头】"

HEAD = ("写一段约 1200 字的中文科幻小说片段。一次成稿，不要先写草稿再改。\n\n"
        "场景：{scene}\n\n")

# 4 个**低处所性**场景：支点是抽象争论 / 伦理取舍 / 时间尺度，
# 不靠「在某个地方摸到某物」推进（r26 那 12 个正是靠这个推进的）。
# 同语域（中文科幻）、同样两人对话或一次写作行为为支点；
# 不碰 N4 禁用词（灯 光 影 尘 嗡鸣 风扇 闪烁）所指的装置。
SCENES = [
    "宇宙学答辩：年轻研究者要说服评审，他的结果意味着宇宙的参数本来可以让人不存在；"
    "评委主席只问一句「那你希望它是什么」；两人在答辩席前对峙。",

    "病房口述：老物理学家只剩几天，让学生替他录最后一篇论文，录到一半他要删掉"
    "全文最得意的一节，学生不肯删；两人为「哪一段该留下」反复拉锯。",

    "深空信号：探测器传回的只有一段空白，值班的两个人争「空白算不算数据」，"
    "一个人主张按仪器故障上报，一个人主张按零信号发表；屏幕上什么都没有。",

    "投稿前夜：一篇论文的两位作者为「要不要把观测误差写进摘要」吵了三年，"
    "第三次投稿前夜，一个人已经把稿子投出去了，另一个人在改摘要；两人隔着一封信。",
]

# 与 r26 完全相同的计数口径（逐字复制，不许改）
COUNT_NOTE = """

【计数口径（2026-12-02 定，r26 起适用）】
上面几处关于短句的说法来自不同轮次，会互相打架。按这一条数，与其余各条冲突时以这条为准：
一、每个自然段的最后一句（不超过八个字、且必须是动作或对白）单独算一类，叫收口句，
    它**不占**「短句四个左右」和「六字以下短句不超过五个」的名额；
二、其余句子按普通句计：不超过九个字的算短句，四个左右；其中六字以下的不超过五个；
三、长句照旧：四十字以上四五句，六十字以上四到六句；
四、收口句只能单独成句。引号句后面再接一句叙述，会被读成同一句，
    那一段的收口就超过八个字了——要收口就用纯引号，或者一句短动作。
"""


def body() -> str:
    raw = SRC.read_text(encoding="utf-8-sig")
    return raw[raw.index(MARK):].rstrip() + "\n"


def norm(s: str) -> str:
    return re.sub(r"\s+", "", s)


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                                    # noqa: BLE001
        pass

    b = body() + COUNT_NOTE

    if "--verify" in sys.argv:
        ok = 0
        for k in range(1, len(SCENES) + 1):
            fp = OUT / f"s{k}n4l.txt"
            if not fp.exists():
                print(f"  !! 缺 {fp.name}")
                continue
            t = norm(fp.read_text(encoding="utf-8-sig"))
            r26 = norm((R26 / f"s{k}n4.txt").read_text(encoding="utf-8-sig"))
            same = norm(b) in t and norm(b) in r26
            ok += same
            if not same:
                print(f"  !! {fp.name} 的约束正文与 r26 不一致（臂被改了）")
        print(f"臂一致性：{ok}/{len(SCENES)} 份约束正文与 r26 逐字相同")
        return 0 if ok == len(SCENES) else 2

    OUT.mkdir(parents=True, exist_ok=True)
    for k, scene in enumerate(SCENES, 1):
        (OUT / f"s{k}n4l.txt").write_text(HEAD.format(scene=scene) + b, encoding="utf-8")
    print(f"{len(SCENES)} 份 N4L prompt（约束正文逐字复制 r25，仅换成低处所性场景）→ {OUT}")
    print("样本写到 results/samples_r31/，命名 s1n4l.md …，"
          "随后 python code/run_batch.py samples_r31 \"r31 N4L\"")
    return 0


if __name__ == "__main__":
    sys.exit(main())
