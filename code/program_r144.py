# -*- coding: utf-8 -*-
"""R144：换判者路线后的仪器校准（官方 DeepSeek）

三件套：
  AA   同段文本左右各一（12 组 × 双向 = 24 次）——期望合计 ≈50%，分侧暴露位置偏置
  AN   真人 vs d_uneven（8 组 × 双向 = 16 次）——旧仪器读数 79–83%，新仪器应同向
  RR   真人对真人（6 组 × 双向 = 12 次）——旧仪器 37.5%（ns），新仪器应同样不可辨
判定：AA 合计落在 40–60% 且分侧不极端一致；AN ≥ 70%；RR 不显著。
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from scipy.stats import binomtest  # noqa: E402

Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"
S66 = ROOT / "results" / "samples_r66"


def cut(t: str, n: int = 900) -> str:
    t = t.strip()
    if len(t) <= n:
        return t
    k = t.rfind("。", 0, n)
    return t[:k + 1] if k > n // 2 else t[:n]


def ask_pair(doc, rnd: str, key: str, x: str, y: str, order: str) -> str | None:
    k = f"{key}|{order}"
    v = P.get(doc, rnd, k)
    if v is None:
        v = P.letter(P.ask(f"{Q_L}\n\n【A】\n{x}\n\n【B】\n{y}"))
        P.put(doc, rnd, k, {"pick": v})
        time.sleep(0.5)
    return v["pick"] if isinstance(v, dict) else None


def tally(pairs, doc, rnd: str, label: str):
    """pairs: [(key, left_text, right_text)]，双向各判一次，返回左臂胜率。"""
    win = tot = 0
    sides = {"AB": [0, 0], "BA": [0, 0]}
    for key, left, right in pairs:
        for order in ("AB", "BA"):
            x, y = (left, right) if order == "AB" else (right, left)
            pick = ask_pair(doc, rnd, f"{key}", x, y, order)
            if pick not in ("A", "B"):
                continue
            tot += 1
            left_won = (pick == "A") if order == "AB" else (pick == "B")
            if left_won:
                win += 1
            sides[order][0 if left_won else 1] += 1
    if tot:
        p = binomtest(win, tot, 0.5).pvalue
        print(f"  {label}: 左臂 {win}/{tot} = {win/tot:.1%}（p={p:.4f}）"
              f"  AB侧 {sides['AB']}  BA侧 {sides['BA']}")
    else:
        print(f"  {label}: 无有效读数")


def main():
    doc = P.load()
    real = [cut(p.read_text(encoding="utf-8")) for p in P.art_files()] if hasattr(P, "art_files") else []
    if not real:
        raw = (ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt").read_text(encoding="utf-8", errors="ignore")
        real = [cut(raw[i * 20000:i * 20000 + 900]) for i in range(12)]
    du = [cut(p.read_text(encoding="utf-8")) for p in sorted(S66.glob("s*du.md"))]

    print("AA（同段文本两侧）")
    tally([(f"aa{i}", t, t) for i, t in enumerate(real[:12])], doc, "R144AA", "AA")

    print("AN（真人在左 vs d_uneven 在右）")
    n = min(len(real), len(du), 8)
    tally([(f"an{i}", real[i], du[i]) for i in range(n)], doc, "R144AN", "真人胜率")

    print("RR（真人对真人）")
    pairs = [(f"rr{i}", real[i], real[i + 1]) for i in range(min(6, len(real) - 1))]
    tally(pairs, doc, "R144RR", "左位真人胜率")


if __name__ == "__main__":
    main()
