# -*- coding: utf-8 -*-
"""R114：H 的偏好轴验证 —— 同一作者内部，对话密集 vs 叙述密集。

从刘慈欣语料切 480 字窗口，按引号密度分成高/低两组（同作者、同语料，只差对话比例），
配对比较，问 H（像人类）/ L（像刘）/ S（具体）。
若 H 明显偏好对话密集组 ⇒ H 在测"对话密度/节奏"，与"人类性"无关。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from program_r83 import LIU  # noqa: E402

Q_H = "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。"
Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"
Q_S = "下面两段中文小说片段，哪一段包含更多具体、可核验的事实或细节？只回答 A 或 B。"


def quote_density(t: str) -> float:
    return (t.count("「") + t.count("“") + t.count("『")) / max(len(t), 1) * 100


def r114(doc):
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    wins = []
    step = 997
    for st in range(0, len(raw) - 900, step):
        w = raw[st:st + 480]
        if len(w) < 400:
            continue
        wins.append(w)
        if len(wins) >= 4000:
            break
    wins.sort(key=quote_density)
    low = wins[:40]          # 引号最少
    high = wins[-40:]        # 引号最多
    print(f"  低对话组引号密度 {sum(map(quote_density, low))/len(low):.2f}，高对话组 {sum(map(quote_density, high))/len(high):.2f}")
    pairs = [(f"qd{i}", high[i], low[i]) for i in range(12)]
    P.run(doc, "R114H", pairs, {"H": Q_H}, "deepseek-flash", "高对话 vs 低对话（H）")
    P.run(doc, "R114L", pairs, {"L": Q_L}, "deepseek-flash", "高对话 vs 低对话（L）")
    P.run(doc, "R114S", pairs, {"S": Q_S}, "deepseek-flash", "高对话 vs 低对话（S）")


if __name__ == "__main__":
    r114(P.load())
