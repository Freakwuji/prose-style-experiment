# -*- coding: utf-8 -*-
"""R99：H 倒置的泛化 —— 换第三位真人作者（江南《龙族》），检验生成臂是否仍然全胜。

若对第三位作者也是 90–100%，则 H 的倒置是判者级现象，不是刘/王两人的特例。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from program_r83 import windows_from  # noqa: E402

Q_H = "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。"
JIANG = ROOT / "作品" / "龙族[1-3部全].txt"
OUT66 = ROOT / "results" / "samples_r66"


def r99(doc):
    if not JIANG.exists():
        print("  缺少江南文本，跳过")
        return
    jiang = windows_from(JIANG.read_text(encoding="utf-8", errors="ignore"), 14)
    print(f"  江南窗口 {len(jiang)}")
    arms = {
        "du": sorted(OUT66.glob("s*du.md")),
        "r44": P.r44_files(),
    }
    for name, files in arms.items():
        pairs = [(f"{name}{i}", files[i % len(files)], jiang[i]) for i in range(min(len(jiang), 12))]
        P.run(doc, f"R99{name}", pairs, {"Q": Q_H}, "deepseek-flash", f"{name} vs 江南（H）")


if __name__ == "__main__":
    r99(P.load())
