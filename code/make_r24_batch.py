# -*- coding: utf-8 -*-
"""R24 · N3：按 2026-12-02 的人评反馈，修「翻译腔」四件事。

用户（唯一人类评者）读稿后的三条直觉，量化后两条成立、一条是反的：
  成立① 后置比喻「X 得像 Y」：人类 P10/中位/P90 全是 0，E 臂 0.4，N2 臂 3.7/千字
  成立② 把字句：人类中位 2.1/千字，E 臂 7.5，N2 臂 8.8（翻译腔标志）
  反例③ 「一个词在上下句连续出现」：我的相邻句实词复用 5.4%，人类 20.9%——人类更多
  另发现：使动词 人类 3.0/千字，N2 臂 0.0（回避了中文使动结构）

N3 = N2 + 四条结构指令（全部可自动验证，不含数值区间）：
  · 不许用「X 得像 / 得像 / 得仿佛」这类后置比喻；要打比方就把比喻放在前面
  · 「把」字句最多三处（全篇），其余改用「动宾」或「被」字
  · 让句子多出现「使 / 让 / 令」这类使动结构
  · 相邻两句之间要有一个实词接得住上一句（不许每句都换新词）

用法：python code/make_r24_batch.py → results/prompts_r24/{s1..s4}n3.txt
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "results" / "prompts_r23"
OUT = ROOT / "results" / "prompts_r24"

FIX = """

【别写翻译腔】
不许写「……得像……」「……得跟……」「……得仿佛……」这种把比喻吊在后面的句子。
要打比方，就把比方放在前头，用「像」起句，或者干脆不打比方。

全篇「把」字句最多三处，其余的改用动宾结构直接说，或者用「被」字。

句子里要多用「使」「让」「令」这类使动的说法，不要总是「A 怎么样，B 怎么样」地并排。

相邻的两句之间，要有一个实词能接住上一句，不要每一句都换一批新词。
"""


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for sid in ("s1", "s2", "s3", "s4"):
        base = (SRC / f"{sid}n2.txt").read_text(encoding="utf-8").rstrip()
        (OUT / f"{sid}n3.txt").write_text(base + FIX, encoding="utf-8")
    print(f"4 份 N3 → {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
