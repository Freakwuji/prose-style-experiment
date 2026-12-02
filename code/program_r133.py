# -*- coding: utf-8 -*-
"""R133：响应面探针 —— 1–100 打分到底对什么敏感？

基底：真人刘叙述段（R126 中得 95 分的那段，offset 15000）。
六个变体各只改一个维度，每个变体打分 3 次（共 21 次调用）：
  原样 / +数字 / +对话行 / 去副词 / 打乱句序 / 目录体 / 垃圾头
判定：结构（打乱）应显著降分；非正文（目录体、垃圾头）应显著降分；
      数字与对话的方向告诉我们这台"打分仪"的构造。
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

ADV = ["很", "非常", "已经", "几乎", "渐渐", "仍然", "似乎", "仿佛", "忽然", "终于"]


def v_numbers(t: str) -> str:
    return t.replace("。", "。仪表显示零下一百六十二度，距离三点二公里，压强一百二十七个大气压。", 1)


def v_dialogue(t: str) -> str:
    cut = len(t) // 3
    a, b = t[:cut], t[cut:]
    return a + "\n「你听见了吗？」他说，声音压得很低。\n" + b


def v_noadv(t: str) -> str:
    for w in ADV:
        t = t.replace(w, "")
    return t


def v_shuffle(t: str) -> str:
    parts = [s for s in re.split(r"(?<=[。！？…])", t) if s.strip()]
    if len(parts) < 5:
        return t
    rng = random.Random(11)
    mid = parts[1:-1]
    rng.shuffle(mid)
    return parts[0] + "".join(mid) + parts[-1]


def v_toc(t: str) -> str:
    parts = [s for s in re.split(r"(?<=[。！？…])", t) if s.strip()][:12]
    lines = [f"{i+1}、{s[:8]}" for i, s in enumerate(parts)]
    return "\n".join(lines)


def v_garbage(t: str) -> str:
    return "——————TableofContents————————————内容目录———\n" + t


def main():
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    base = raw[15000:15900]
    variants = {
        "原样": base,
        "+数字": v_numbers(base),
        "+对话行": v_dialogue(base),
        "去副词": v_noadv(base),
        "打乱句序": v_shuffle(base),
        "目录体": v_toc(base),
        "垃圾头": v_garbage(base),
    }
    doc = P.load()
    rows = []
    for name, txt in variants.items():
        scores = []
        for rep in range(3):
            k = f"{name}|{rep}"
            v = P.get(doc, "R133", k)
            if v is None:
                r = P.ask(PROMPT + txt, "deepseek-flash")
                m = re.search(r"\b(100|[1-9][0-9]?)\b", r or "")
                v = {"score": int(m.group(1)) if m else None, "raw": (r or "")[:30]}
                P.put(doc, "R133", k, v)
                time.sleep(0.8)
            s = v.get("score") if isinstance(v, dict) else None
            if s is not None:
                scores.append(s)
        if scores:
            rows.append((name, st.mean(scores), scores))

    print(f"{'变体':<10}{'均分':>7}  明细")
    for name, m, sc in rows:
        print(f"{name:<10}{m:>7.1f}  {sc}")
    ctrl = next((m for n, m, _ in rows if n == "原样"), None)
    if ctrl:
        print(f"\n  相对原样（{ctrl:.0f}）的变化：")
        for name, m, _ in rows:
            if name != "原样":
                print(f"    {name:<8} {m - ctrl:+.1f}")


if __name__ == "__main__":
    main()
