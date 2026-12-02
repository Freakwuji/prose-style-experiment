# -*- coding: utf-8 -*-
"""R138：长度控制 —— 长度本身会不会改变 1–100 分数？

真人段与生成臂各取 500 / 900 / 1300 字三档，每档 2 次（12 次调用）。
若长度有单调效应 ⇒ 跨长度比较（真人 900 vs 臂 1300）存在混淆。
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
S66 = ROOT / "results" / "samples_r66"


def main():
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    real = raw[15000:15000 + 1300]
    arm = (S66 / "s10du.md").read_text(encoding="utf-8")
    doc = P.load()
    for name, txt in (("真人", real), ("生成臂", arm)):
        print(f"\n  {name}：")
        for n in (500, 900, 1300):
            seg = txt[:n]
            scores = []
            for rep in range(2):
                k = f"{name}|{n}|{rep}"
                v = P.get(doc, "R138", k)
                if v is None:
                    r = P.ask(PROMPT + seg, "deepseek-flash")
                    m = re.search(r"\b(100|[1-9][0-9]?)\b", r or "")
                    v = {"score": int(m.group(1)) if m else None}
                    P.put(doc, "R138", k, v)
                    time.sleep(0.8)
                s = v.get("score") if isinstance(v, dict) else None
                if s is not None:
                    scores.append(s)
            if scores:
                print(f"    {n:>5} 字：{st.mean(scores):>5.1f}  {scores}")


if __name__ == "__main__":
    main()
