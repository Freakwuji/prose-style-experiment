# -*- coding: utf-8 -*-
"""R83：作者特异性检验 —— 刘慈欣真人文本 vs 王晋康真人文本（同为已发表中国科幻）。

三问：
  Q_Liu  ：哪一段更像刘慈欣已发表作品的文风？（应偏向刘）
  Q_Wang ：哪一段更像王晋康已发表作品的文风？（应偏向王）
  Q_Human：哪一段更像一位人类作家写的？（两人都是人，应 ≈50%）

若 Q_Liu/Q_Wang 都停在 50% 附近，说明判者分不出作者 ⇒ 2B（作者特异性）在该仪器上不可测，
此前"真人 96% 胜所有臂"只能解释为"已发表 vs 生成"。
"""
from __future__ import annotations

import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402
import program_r53 as P  # noqa: E402

LIU = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
WANG_DIR = ROOT / "作品" / "_H带外部" / "王晋康"


def windows_from(text: str, n: int, win: int = 480, skip: int = 3000) -> list[str]:
    t = re.sub(r"\s+", "", text)
    idx = list(G.CJK.finditer(t))
    if len(idx) < skip + win:
        return []
    out = []
    usable = len(idx) - skip - win
    step = max(1, usable // n)
    for i in range(n):
        st = skip + i * step
        out.append(t[idx[st].start(): idx[st + win - 1].end()])
    return out


def r83(doc):
    rng = random.Random(20261202)
    liu = windows_from(LIU.read_text(encoding="utf-8", errors="ignore"), 14)
    wang_files = sorted(WANG_DIR.glob("*.txt"))
    wang = []
    for f in wang_files:
        w = windows_from(f.read_text(encoding="utf-8", errors="ignore"), 1)
        if w:
            wang.append(w[0])
        if len(wang) >= 14:
            break
    print(f"  刘慈欣窗口 {len(liu)}，王晋康窗口 {len(wang)}（来自 {len(wang_files)} 篇）")
    pairs = [(f"liu{i}-wang{i}", liu[i], wang[i]) for i in range(min(len(liu), len(wang), 12))]
    Q = {
        "Liu": "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。",
        "Wang": "下面两段中文小说片段，哪一段更像王晋康已发表作品的文风？只回答 A 或 B。",
        "Human": "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。",
    }
    for name, q in Q.items():
        P.run(doc, f"R83{name}", pairs, {"Q": q}, "deepseek-flash", f"刘慈欣 vs 王晋康（{name}）")


if __name__ == "__main__":
    r83(P.load())
