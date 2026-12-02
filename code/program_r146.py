# -*- coding: utf-8 -*-
"""R146：新路线上的真人基准 + qwen3.8-flash vs deepseek-flash 配对检验。

顺序：先配对（决定性），再真人打分（基准）。
  judge  深 vs qwen38：6 组 × 双向 = 12 次（L 问句，cap=512）
  real   真人刘 14 段打分（cap=512），与已缓存的臂分并列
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
from scipy.stats import mannwhitneyu  # noqa: E402

S109 = ROOT / "results" / "samples_r109"
S145 = ROOT / "results" / "samples_r145"
Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"
SCORE_Q = ("下面是一段中文小说片段。请只给出一个 1–100 的整数分数，"
           "表示它在文风上与刘慈欣已发表作品的相似程度（1 = 完全不像，100 = 非常像）。"
           "只回答数字，不要解释。\n\n")


def cut(t: str, n: int = 1200) -> str:
    t = t.strip()
    if len(t) <= n:
        return t
    k = t.rfind("。", 0, n)
    return t[:k + 1] if k > n // 2 else t[:n]


def judge(doc):
    a = [cut(p.read_text(encoding="utf-8")) for p in sorted(S109.glob("base_*.md"))]
    b = [cut(p.read_text(encoding="utf-8")) for p in sorted(S145.glob("qwen38flash_*.md"))]
    n = min(len(a), len(b))
    win = tot = 0
    sides = {"AB": [0, 0], "BA": [0, 0]}
    for i in range(n):
        for order in ("AB", "BA"):
            x, y = (a[i], b[i]) if order == "AB" else (b[i], a[i])
            k = f"qs|{i}|{order}"
            v = P.get(doc, "R146J", k)
            if v is None:
                v = P.letter(P.ask(f"{Q_L}\n\n【A】\n{x}\n\n【B】\n{y}", cap=512))
                P.put(doc, "R146J", k, {"pick": v})
                time.sleep(0.5)
            pick = v["pick"] if isinstance(v, dict) else None
            if pick in ("A", "B"):
                tot += 1
                lw = (pick == "A") if order == "AB" else (pick == "B")
                win += 1 if lw else 0
                sides[order][0 if lw else 1] += 1
    print(f"  deepseek-flash 胜率：{win}/{tot} = {win/max(tot,1):.1%}"
          f"  AB侧 {sides['AB']} BA侧 {sides['BA']}")


def real_scores(doc):
    raw = (ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt").read_text(encoding="utf-8", errors="ignore")
    wins = [raw[i * 5000:i * 5000 + 900] for i in range(14)]
    scores = []
    for i, t in enumerate(wins):
        k = f"real|{i}"
        v = P.get(doc, "R146S", k)
        if v is None:
            r = P.ask(SCORE_Q + t, cap=512, effort=None)
            m = re.search(r"\b(100|[1-9][0-9]?)\b", r or "")
            v = {"score": int(m.group(1)) if m else None}
            P.put(doc, "R146S", k, v)
            time.sleep(0.5)
        s = v.get("score") if isinstance(v, dict) else None
        if s is not None:
            scores.append(s)
    if scores:
        print(f"  真人刘（新仪器）：{st.mean(scores):.1f} ± {st.stdev(scores)/len(scores)**0.5:.1f}"
              f"  n={len(scores)}  档位={sorted(set(scores))}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "judge"
    doc = P.load()
    if cmd == "judge":
        judge(doc)
    else:
        real_scores(doc)
