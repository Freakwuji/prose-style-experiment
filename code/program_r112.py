# -*- coding: utf-8 -*-
"""R112：判者读的是局部词面还是结构？—— 打乱句序的负对照。

取真人文本（刘慈欣语料 + excerpts），生成"原序"与"句级打乱"两个版本，同源同字：
  若判者偏好原序 ⇒ 它在读结构；
  若打平 ⇒ 它在读局部词面（与分类器结果一致：n-gram 层面无差异）。
三问各 12 对 × 双向：L（像刘）、H（像人）、S（具体）。
"""
from __future__ import annotations

import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from program_r83 import LIU, windows_from  # noqa: E402

Q_H = "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。"
Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"
Q_S = "下面两段中文小说片段，哪一段包含更多具体、可核验的事实或细节？只回答 A 或 B。"


def split_sent(t: str) -> list[str]:
    return [s for s in re.split(r"(?<=[。！？…])", t) if s.strip()]


def shuffle_sents(t: str, seed: int) -> str:
    parts = split_sent(t)
    if len(parts) < 4:
        return t
    rng = random.Random(seed)
    idx = list(range(len(parts)))
    # 只打乱中间部分，保留首尾，避免"开头即乱"的明显痕迹
    mid = idx[1:-1]
    rng.shuffle(mid)
    out = [parts[0]] + [parts[i] for i in mid] + [parts[-1]]
    return "".join(out)


def r112(doc):
    liu = windows_from(LIU.read_text(encoding="utf-8", errors="ignore"), 14)[:12]
    pairs = [(f"sh{i}", t, shuffle_sents(t, i)) for i, t in enumerate(liu)]
    changed = sum(1 for _, a, b in pairs if a != b)
    print(f"  配对 {len(pairs)}（实际改序 {changed}）")
    P.run(doc, "R112L", pairs, {"L": Q_L}, "deepseek-flash", "原序 vs 打乱（L）")
    P.run(doc, "R112H", pairs, {"H": Q_H}, "deepseek-flash", "原序 vs 打乱（H）")
    P.run(doc, "R112S", pairs, {"S": Q_S}, "deepseek-flash", "原序 vs 打乱（S）")


if __name__ == "__main__":
    r112(P.load())
