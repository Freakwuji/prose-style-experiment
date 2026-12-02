# -*- coding: utf-8 -*-
"""R135：打分仪的"袋中字符"检验 —— 字符随机重排后还高分吗？

三个变体（各 3 次）：
  charshuffle：把整段字符随机打乱（不可读，但字符分布与真人完全相同）
  mixed：把本段句子与另一部刘慈欣作品的句子交替拼接（仍是刘的文字）
  renamed：只把人物名替换成虚构名（测试是否依赖专名）
若 charshuffle 仍得高分 ⇒ 打分仪是"字符袋检测器"，与文风无关。
"""
from __future__ import annotations

import random
import re
import statistics as st
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from program_r83 import LIU  # noqa: E402

PROMPT = ("下面是一段中文小说片段。请只给出一个 1–100 的整数分数，"
          "表示它在文风上与刘慈欣已发表作品的相似程度（1 = 完全不像，100 = 非常像）。"
          "只回答数字，不要解释。\n\n")


def char_shuffle(t: str, seed: int = 3) -> str:
    chars = [c for c in t if not c.isspace()]
    random.Random(seed).shuffle(chars)
    return "".join(chars)


def mixed(t: str, other: str) -> str:
    a = [s for s in re.split(r"(?<=[。！？…])", t) if s.strip()]
    b = [s for s in re.split(r"(?<=[。！？…])", other) if s.strip()]
    out = []
    for i in range(min(len(a), len(b))):
        out.append(a[i])
        out.append(b[i])
    return "".join(out)


def renamed(t: str) -> str:
    for src, dst in (("刘欣", "张三"), ("丁仪", "李四"), ("琼斯", "王五")):
        t = t.replace(src, dst)
    return t


def main():
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    base = raw[15000:15900]
    other = raw[400000:400900]
    variants = {
        "原样": base,
        "字符乱序": char_shuffle(base),
        "双作品拼接": mixed(base, other),
        "改人名": renamed(base),
    }
    doc = P.load()
    rows = []
    for name, txt in variants.items():
        scores = []
        for rep in range(3):
            k = f"{name}|{rep}"
            v = P.get(doc, "R135", k)
            if v is None:
                r = P.ask(PROMPT + txt, "deepseek-flash")
                m = re.search(r"\b(100|[1-9][0-9]?)\b", r or "")
                v = {"score": int(m.group(1)) if m else None}
                P.put(doc, "R135", k, v)
                time.sleep(0.8)
            s = v.get("score") if isinstance(v, dict) else None
            if s is not None:
                scores.append(s)
        if scores:
            rows.append((name, st.mean(scores), scores))
    print(f"{'变体':<12}{'均分':>7}  明细")
    for name, m, sc in rows:
        print(f"{name:<12}{m:>7.1f}  {sc}")


if __name__ == "__main__":
    main()
