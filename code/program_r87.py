# -*- coding: utf-8 -*-
"""R87：反向检查 —— 把「真人 vs 生成」的 H 问句重做，但真人一侧改用 R85 同源的刘慈欣语料窗口。
      r44 vs 刘慈欣(语料)、uneven vs 刘慈欣(语料)，H 问句，各 12 对双向。
R88：刘慈欣(语料) vs 王晋康(语料) 在 H 问句下 n=48 —— H 对作者有没有任何信号。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
import program_r60 as Q  # noqa: E402
from program_r83 import LIU, windows_from  # noqa: E402
from program_r84 import wang_windows  # noqa: E402

Q_H = "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。"


def r87(doc):
    liu = windows_from(LIU.read_text(encoding="utf-8", errors="ignore"), 14)
    r44 = P.r44_files()
    uneven = sorted(Q.OUT.glob("s*uneven.md"))
    pairs_r44 = [(f"r{i}-liu{i}", r44[i % len(r44)], liu[i]) for i in range(min(len(liu), 12))]
    pairs_un = [(f"u{i}-liu{i}", uneven[i % len(uneven)], liu[i]) for i in range(min(len(liu), 12))]
    P.run(doc, "R87r44", pairs_r44, {"Q": Q_H}, "deepseek-flash", "r44 vs 刘慈欣(语料)")
    P.run(doc, "R87un", pairs_un, {"Q": Q_H}, "deepseek-flash", "uneven vs 刘慈欣(语料)")


def r88(doc):
    liu = windows_from(LIU.read_text(encoding="utf-8", errors="ignore"), 26)
    wang = wang_windows(26)
    n = min(len(liu), len(wang), 24)
    pairs = [(f"liu{i}-wang{i}", liu[i], wang[i]) for i in range(n)]
    P.run(doc, "R88", pairs, {"Q": Q_H}, "deepseek-flash", "刘慈欣 vs 王晋康（H）")


if __name__ == "__main__":
    rounds = sys.argv[1:] or ["R87", "R88"]
    doc = P.load()
    for r in rounds:
        {"R87": r87, "R88": r88}.get(r, lambda _: None)(doc)
