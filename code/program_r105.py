# -*- coding: utf-8 -*-
"""R105（低 API）：判者资质电池 —— A/A 校准 + 窗口起点格式对照。

A/A：同一段文本放两侧，24 次（12 真人 + 12 生成），期望 50%。任何偏离都是纯位置偏置。
格式：同一篇真人文本、同样 480 字，只改起点——
      M = 半句开头（模仿 excerpts_r27b 的截法）
      S = 句首开头（模仿生成样本的天然起点）
      12 对 × 双向 × {H, L} = 48 次。若判者系统性偏好 S，则今天的真人侧被格式拖累。
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from program_r83 import LIU  # noqa: E402

Q_H = "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。"
Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"
OUT66 = ROOT / "results" / "samples_r66"


def cut_mid(text: str, start: int, win: int = 480) -> str | None:
    """从 start 起切 win 个汉字，且起点不在句首。"""
    t = text
    seg = t[start:start + win * 2]
    if len(seg) < win * 2:
        return None
    return seg[:win]


def cut_sentence(text: str, start: int, win: int = 480) -> str | None:
    """从 start 之后第一个句末标点之后开始切 win 个汉字。"""
    t = text[start:start + win * 3]
    for i, ch in enumerate(t):
        if ch in "。！？…" and i + win < len(t):
            return t[i + 1:i + 1 + win]
    return None


def r105a(doc):
    real = [p.read_text(encoding="utf-8") for p in P.real_files()][:12]
    gen = [p.read_text(encoding="utf-8") for p in sorted(OUT66.glob("s*du.md"))][:12]
    texts = [("real", t) for t in real] + [("gen", t) for t in gen]
    pairs = [(f"aa{i}", t, t) for i, (_, t) in enumerate(texts)]
    P.run(doc, "R105a", pairs, {"H": Q_H}, "deepseek-flash", "同一文本")


def r105b(doc):
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    rng = random.Random(7)
    pairs = []
    tries = 0
    while len(pairs) < 12 and tries < 400:
        tries += 1
        st = rng.randrange(4000, len(raw) - 3000)
        m = cut_mid(raw, st)
        s = cut_sentence(raw, st + 20)
        if not m or not s or len(m) < 400 or len(s) < 400:
            continue
        pairs.append((f"fmt{len(pairs)}", m, s))
    print(f"  格式对照配对 {len(pairs)}")
    P.run(doc, "R105bH", pairs, {"H": Q_H}, "deepseek-flash", "半句 vs 句首（H）")
    P.run(doc, "R105bL", pairs, {"L": Q_L}, "deepseek-flash", "半句 vs 句首（L）")


if __name__ == "__main__":
    doc = P.load()
    for r in (sys.argv[1:] or ["R105a", "R105b"]):
        {"R105a": r105a, "R105b": r105b}.get(r, lambda _: None)(doc)
