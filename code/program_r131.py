# -*- coding: utf-8 -*-
"""R131：分层真人基准 —— 只用叙述密集窗口（引号 <0.5/百字）重打分。

对照 R126 的随机窗口基准（73.6）与 d_uneven（48.2），看"真人基准被低估"多少。
12 次调用。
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
from scipy.stats import mannwhitneyu  # noqa: E402

PROMPT = ("下面是一段中文小说片段。请只给出一个 1–100 的整数分数，"
          "表示它在文风上与刘慈欣已发表作品的相似程度（1 = 完全不像，100 = 非常像）。"
          "只回答数字，不要解释。\n\n")


def q(t: str) -> float:
    return (t.count("「") + t.count("“") + t.count("『")) / max(len(t), 1) * 100


def main():
    doc = P.load()
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    wins = []
    for off in range(0, len(raw) - 900, 3000):
        w = raw[off:off + 900]
        if len(w) < 800:
            continue
        if "TableofContents" in w or "内容目录" in w:
            continue
        wins.append(w)
        if len(wins) >= 2000:
            break
    narr = [w for w in wins if q(w) < 0.5]
    print(f"  候选 {len(wins)} 段，其中叙述密集（引号<0.5）{len(narr)} 段（{len(narr)/len(wins):.0%}）")
    sel = narr[:12]
    scores = []
    for i, t in enumerate(sel):
        k = f"narr|{i}"
        v = P.get(doc, "R131", k)
        if v is None:
            r = P.ask(PROMPT + t, "deepseek-flash")
            m = re.search(r"\b(100|[1-9][0-9]?)\b", r or "")
            v = {"score": int(m.group(1)) if m else None}
            P.put(doc, "R131", k, v)
            time.sleep(0.8)
        s = v.get("score") if isinstance(v, dict) else None
        if s is not None:
            scores.append(s)
    print(f"  叙述密集真人基准：{st.mean(scores):.1f} ± {st.stdev(scores)/len(scores)**0.5:.1f}  {scores}")
    print(f"  对照：随机窗口基准 73.6、d_uneven 48.2（R126）")

    du = [v["score"] for k, v in doc["data"].get("R126", {}).items()
          if isinstance(v, dict) and k.startswith("d_uneven|") and v.get("score")]
    if du:
        u, p = mannwhitneyu(scores, du, alternative="greater")
        print(f"  叙述真人 vs d_uneven：{st.mean(scores):.1f} vs {st.mean(du):.1f}，p={p:.4f}")


if __name__ == "__main__":
    main()
