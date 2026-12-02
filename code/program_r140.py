# -*- coding: utf-8 -*-
"""R140：场景断点检验 —— 窗口跨越两个不相干场景时，分数是否掉到低分层？

取 95 分真人段，在中点插入同作品另一处的段落（同作者、同作品、不同场景），
与原样、与"插入相邻段落"（同场景续写）三种对照，各 2 次（6 次调用）。
若"跨场景拼接"掉到 28–38 ⇒ 真人双峰 = 窗口跨越场景断点。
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
    base = raw[15000:15900]
    far = raw[400000:400450]      # 远端的另一处（同作者，大概率不同场景）
    near = raw[15900:16350]       # 紧邻的后续（同场景）
    mid = len(base) // 2
    variants = {
        "原样": base,
        "插远端(跨场景)": base[:mid] + "\n" + far + "\n" + base[mid:],
        "插紧邻(同场景)": base[:mid] + "\n" + near + "\n" + base[mid:],
    }
    doc = P.load()
    for name, txt in variants.items():
        scores = []
        for rep in range(2):
            k = f"{name}|{rep}"
            v = P.get(doc, "R140", k)
            if v is None:
                r = P.ask(PROMPT + txt, "deepseek-flash")
                m = re.search(r"\b(100|[1-9][0-9]?)\b", r or "")
                v = {"score": int(m.group(1)) if m else None}
                P.put(doc, "R140", k, v)
                time.sleep(0.8)
            s = v.get("score") if isinstance(v, dict) else None
            if s is not None:
                scores.append(s)
        if scores:
            print(f"  {name:<14}{st.mean(scores):>6.1f}  {scores}")


if __name__ == "__main__":
    main()
