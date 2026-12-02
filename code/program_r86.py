# -*- coding: utf-8 -*-
"""R86：(a) 刘 vs 王 在「更像王晋康」下加样本到 n=48（检验方向对称性）
        (b) d_uneven vs 王晋康 在「更像一位人类作家写的」下（H 是否连对另一位真人也会翻）
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from program_r83 import LIU, windows_from  # noqa: E402
from program_r84 import wang_windows  # noqa: E402

OUT66 = ROOT / "results" / "samples_r66"
Q_WANG = "下面两段中文小说片段，哪一段更像王晋康已发表作品的文风？只回答 A 或 B。"
Q_H = "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。"


def r86(doc):
    liu = windows_from(LIU.read_text(encoding="utf-8", errors="ignore"), 26)
    wang = wang_windows(26)
    n = min(len(liu), len(wang), 24)
    pairs = [(f"liu{i}-wang{i}", liu[i], wang[i]) for i in range(n)]
    P.run(doc, "R86w", pairs, {"Q": Q_WANG}, "deepseek-flash", "刘慈欣 vs 王晋康（问王）")
    du = sorted(OUT66.glob("s*du.md"))
    pairs2 = [(f"du{i}-w{i}", du[i % len(du)], wang[i]) for i in range(min(len(wang), 12))]
    P.run(doc, "R86h", pairs2, {"Q": Q_H}, "deepseek-flash", "d_uneven vs 王晋康（问人类）")


if __name__ == "__main__":
    r86(P.load())
