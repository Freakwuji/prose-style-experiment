# -*- coding: utf-8 -*-
"""R129：1–100 口径下，R126 的 4 段低分真人文本重测（4 次调用）。

若仍低（≤40）⇒ 双峰是文本驱动的信号；若回到 60–80 ⇒ 是逐条噪声。
"""
from __future__ import annotations

import re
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
LOW = {1: 35, 2: 35, 7: 38, 8: 38}


def main():
    doc = P.load()
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    for i, old in LOW.items():
        t = raw[i * 5000:i * 5000 + 900]
        k = f"real_刘|{i}"
        v = P.get(doc, "R129", k)
        if v is None:
            r = P.ask(PROMPT + t, "deepseek-flash")
            m = re.search(r"\b(100|[1-9][0-9]?)\b", r or "")
            v = {"score": int(m.group(1)) if m else None, "raw": (r or "")[:30]}
            P.put(doc, "R129", k, v)
            time.sleep(0.8)
        new = v.get("score") if isinstance(v, dict) else None
        print(f"  #{i}  R126={old} → R129={new}")


if __name__ == "__main__":
    main()
