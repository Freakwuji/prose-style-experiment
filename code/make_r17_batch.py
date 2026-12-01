# -*- coding: utf-8 -*-
"""R17 · M4 = 裸场景提示词（删掉 E 的全部 10 个约束块）。

背景（`PROGRESS.md` §十七）：M1（删版面块）= 50%、M2（删纹理块）= 56%、M3（删负面清单）= 31%，
三份消融都测不出干净的掉幅。单块删除既然都没事，就做**最大对比**：
只留"写约 1200 字 + 场景句"，其余全删。

这个臂同时充当一个复现检验：K（R12，20.8%）与 L（R13，20%）都是短提示词，
M4 若落在 20–30%，说明**有效成分是"具体约束的总量"**，删哪一块都不影响，短提示词才致命。

用法：python code/make_r17_batch.py → results/prompts_r17/{s1..s4}m4.txt
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "results" / "prompts_r7"
OUT = ROOT / "results" / "prompts_r17"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    n = 0
    for sid in ("s1", "s2", "s3", "s4"):
        text = (SRC / f"{sid}e.txt").read_text(encoding="utf-8")
        scen = [ln for ln in text.splitlines() if ln.startswith("场景：")][0]
        body = ("写一段约 1200 字的中文科幻小说片段。一次成稿，不要先写草稿再改。\n\n"
                + scen + "\n")
        (OUT / f"{sid}m4.txt").write_text(body, encoding="utf-8")
        n += 1
    print(f"{n} 份裸场景提示词 → {OUT}（约 130 字，E 是约 1000 字）")
    print(f"生成量：{n} 份；配对 n=16（8 判者 × 2 题，正反双版本）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
