# -*- coding: utf-8 -*-
"""R139：切片边界检验 —— 真人低分层（28–38）是否只是"从中间切出来的片段"？

取 95 分的真人段，做三种边界：
  洁净：从段首到句号结束（原样）
  中句起：去掉开头第一个完整句，从半句开始
  中句止：在第 900 字附近硬截断
每变体 2 次（6 次调用）。若"中句起/中句止"掉到 28–38 带 ⇒ 双峰是切片伪影。
"""
from __future__ import annotations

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


def main():
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    clean = raw[15000:15900]
    # 中句起：从第一个句号之后 20 字开始
    first = re.search(r"[。！？]", clean)
    mid_start = clean[first.end() + 12:] if first else clean[300:]
    # 中句止：硬截断在第 700 字（不保证句末）
    mid_end = clean[:700]
    variants = {"洁净原样": clean, "中句起": mid_start, "中句止": mid_end}
    doc = P.load()
    for name, txt in variants.items():
        scores = []
        for rep in range(2):
            k = f"{name}|{rep}"
            v = P.get(doc, "R139", k)
            if v is None:
                r = P.ask(PROMPT + txt, "deepseek-flash")
                m = re.search(r"\b(100|[1-9][0-9]?)\b", r or "")
                v = {"score": int(m.group(1)) if m else None}
                P.put(doc, "R139", k, v)
                time.sleep(0.8)
            s = v.get("score") if isinstance(v, dict) else None
            if s is not None:
                scores.append(s)
        if scores:
            print(f"  {name:<8}{st.mean(scores):>6.1f}  {scores}  （首字：{txt[:12]}…）")


if __name__ == "__main__":
    main()
