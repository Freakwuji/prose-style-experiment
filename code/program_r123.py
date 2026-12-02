# -*- coding: utf-8 -*-
"""R123：换任务形式 —— 绝对打分（1–10）而非配对比较。

对每段文本单独问"刘慈欣文风相似度 1–10 分"，比较真人 vs 各生成臂的均分。
若真人显著高于臂、且臂之间有梯度 ⇒ 打分口径可以替代已饱和的配对法。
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

PROMPT = ("下面是一段中文小说片段。请只给出一个 1–10 的整数分数，"
          "表示它在文风上与刘慈欣已发表作品的相似程度（1 = 完全不像，10 = 非常像）。"
          "只回答数字，不要解释。\n\n")
S28 = ROOT / "results" / "samples_r28"
S44 = ROOT / "results" / "samples_r44"
S66 = ROOT / "results" / "samples_r66"


def score(text: str, tag: str, i: int, doc) -> int | None:
    k = f"{tag}|{i}"
    v = P.get(doc, "R123", k)
    if v is None:
        raw = P.ask(PROMPT + text, "deepseek-flash")
        m = re.search(r"\b(10|[1-9])\b", raw or "")
        v = {"score": int(m.group(1)) if m else None, "raw": (raw or "")[:40]}
        P.put(doc, "R123", k, v)
        P.time.sleep(0.8)
    return v.get("score") if isinstance(v, dict) else None


def main():
    doc = P.load()
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    groups = {
        "real_刘": [raw[i * 8000:i * 8000 + 900] for i in range(8)],
        "d_uneven": [p.read_text(encoding="utf-8")[:1300] for p in sorted(S66.glob("s*du.md"))[:8]],
        "r44": [p.read_text(encoding="utf-8")[:1300] for p in sorted(S44.glob("s*r44.md"))[:8]],
        "d": [p.read_text(encoding="utf-8")[:1300] for p in sorted(S28.glob("s?d.md"))[:6]],
    }
    print(f"{'来源':<10}{'n':>3}{'均分':>7}  明细")
    for name, texts in groups.items():
        scores, detail = [], []
        for i, t in enumerate(texts):
            s = score(t, name, i, doc)
            detail.append(str(s))
            if s is not None:
                scores.append(s)
            else:
                print(f"  {name}_{i} 无分数")
        if scores:
            print(f"{name:<10}{len(scores):>3}{sum(scores)/len(scores):>7.2f}  [{', '.join(detail)}]")


if __name__ == "__main__":
    main()
