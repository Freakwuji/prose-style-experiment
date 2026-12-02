# -*- coding: utf-8 -*-
"""R136：专名替换实验 —— 打分的差距是"文风"还是"专名/词表归属"？

把 d_uneven 样本里的人物名、地点名机械替换成刘慈欣作品中的专名（只改名字，句子一字不动），
比较替换前后的 1–100 分数（原分来自 R126 缓存）。
若替换后分数显著上跳 ⇒ 打分仪主要在测"是否属于刘慈欣的词表/世界"，而非文风。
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
from scipy.stats import wilcoxon  # noqa: E402

PROMPT = ("下面是一段中文小说片段。请只给出一个 1–100 的整数分数，"
          "表示它在文风上与刘慈欣已发表作品的相似程度（1 = 完全不像，100 = 非常像）。"
          "只回答数字，不要解释。\n\n")
S66 = ROOT / "results" / "samples_r66"
MAP = {"老周": "丁仪", "小林": "叶文洁", "阿列克谢": "汪淼",
       "木卫二": "红岸基地", "海燕号": "墨子号", "钻探舱": "红岸发射台"}


def swap(t: str) -> str:
    for a, b in MAP.items():
        t = t.replace(a, b)
    return t


def main():
    doc = P.load()
    files = sorted(S66.glob("s*du.md"))
    old_scores, new_scores = [], []
    print(f"  {'样本':<10}{'原分':>5}{'替换后':>7}")
    for i, f in enumerate(files):
        old = P.get(doc, "R126", f"d_uneven|{i}")
        os_ = old.get("score") if isinstance(old, dict) else None
        txt = swap(f.read_text(encoding="utf-8")[:1300])
        k = f"swap|{i}"
        v = P.get(doc, "R136", k)
        if v is None:
            r = P.ask(PROMPT + txt, "deepseek-flash")
            m = re.search(r"\b(100|[1-9][0-9]?)\b", r or "")
            v = {"score": int(m.group(1)) if m else None}
            P.put(doc, "R136", k, v)
            time.sleep(0.8)
        ns = v.get("score") if isinstance(v, dict) else None
        print(f"  {f.stem:<10}{os_ if os_ else '—':>5}{ns if ns else '—':>7}")
        if os_ and ns:
            old_scores.append(os_)
            new_scores.append(ns)
    if old_scores:
        print(f"\n  替换前 {st.mean(old_scores):.1f} → 替换后 {st.mean(new_scores):.1f}"
              f"（Δ={st.mean(new_scores)-st.mean(old_scores):+.1f}）")
        if len(old_scores) >= 5 and any(a != b for a, b in zip(old_scores, new_scores)):
            try:
                s, p = wilcoxon(old_scores, new_scores)
                print(f"  Wilcoxon p={p:.4f}")
            except Exception as e:  # noqa: BLE001
                print(f"  Wilcoxon 失败：{type(e).__name__}")


if __name__ == "__main__":
    main()
