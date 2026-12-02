# -*- coding: utf-8 -*-
"""R115：H 的轴之二 —— 同一作者内部，句长高离散 vs 低离散。

生成臂的句长 SD 为 10–17，真人 24.3；若 H 偏好低离散，即可解释"H 偏向生成臂"。
"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from program_r83 import LIU  # noqa: E402

Q_H = "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。"
Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"


def sd_of(t: str) -> float:
    parts = [s for s in re.split(r"(?<=[。！？…])", t) if s.strip()]
    L = [len(re.sub(r"\s", "", s)) for s in parts]
    return st.pstdev(L) if len(L) >= 4 else 0.0


def r115(doc):
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    wins = []
    for st_ in range(0, len(raw) - 900, 997):
        w = raw[st_:st_ + 480]
        if len(w) >= 400 and sd_of(w) > 1:
            wins.append(w)
        if len(wins) >= 3000:
            break
    wins.sort(key=sd_of)
    low = wins[:40]
    high = wins[-40:]
    print(f"  低离散组 SD≈{st.mean(map(sd_of, low)):.1f}，高离散组 SD≈{st.mean(map(sd_of, high)):.1f}")
    pairs = [(f"sd{i}", high[i], low[i]) for i in range(12)]
    P.run(doc, "R115H", pairs, {"H": Q_H}, "deepseek-flash", "高离散 vs 低离散（H）")
    P.run(doc, "R115L", pairs, {"L": Q_L}, "deepseek-flash", "高离散 vs 低离散（L）")


if __name__ == "__main__":
    r115(P.load())
