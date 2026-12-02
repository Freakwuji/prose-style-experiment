# -*- coding: utf-8 -*-
"""R118：L 的分辨上限 + 段落维度（零 API 部分）。

A) 真人刘 vs 真人刘（相隔很远的两个片段）——若 L 打平，说明 L 判的是"是否刘慈欣"这个二元属性，
   而不是"刘慈欣程度"的连续刻度 ⇒ 用它给生成臂排序在原理上不成立。
B) 段落特征（保留换行）：段落数、平均段长、对话行占比。此前 windows() 抹掉换行，此维度一直缺测。
"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from program_r83 import LIU  # noqa: E402

Q_H = "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。"
Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"


def r118a(doc):
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    n = len(raw)
    pairs = []
    for i in range(12):
        a = raw[i * 9000:i * 9000 + 700]
        b = raw[n - (i + 1) * 9000 - 700:n - (i + 1) * 9000]
        if len(a) >= 600 and len(b) >= 600:
            pairs.append((f"rr{i}", a[:480], b[:480]))
    print(f"  真人-真人配对 {len(pairs)}")
    P.run(doc, "R118L", pairs, {"L": Q_L}, "deepseek-flash", "真人A vs 真人B（L）")
    P.run(doc, "R118H", pairs, {"H": Q_H}, "deepseek-flash", "真人A vs 真人B（H）")


def para_stats(t: str) -> dict:
    paras = [x.strip() for x in re.split(r"\n+", t) if x.strip()]
    if not paras:
        return {}
    dl = sum(1 for p in paras if p[0] in "「“『")
    return {"段数": len(paras), "平均段长": st.mean(len(p) for p in paras),
            "对话行%": dl / len(paras) * 100}


def r118b():
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    liu_win = [raw[i * 1200:i * 1200 + 900] for i in range(120)]
    groups = {"real_刘": liu_win}
    for name, folder, pat in [
        ("r44", ROOT / "results" / "samples_r44", "s*r44.md"),
        ("d_uneven", ROOT / "results" / "samples_r66", "s*du.md"),
        ("r109_base", ROOT / "results" / "samples_r109", "base_*.md"),
        ("r117_fs", ROOT / "results" / "samples_r117", "fs_*.md"),
    ]:
        groups[name] = [f.read_text(encoding="utf-8") for f in sorted(folder.glob(pat))]
    print(f"\n{'来源':<12}{'n':>4}{'段数':>7}{'平均段长':>10}{'对话行%':>9}")
    for name, texts in groups.items():
        rows = [para_stats(t) for t in texts]
        rows = [r for r in rows if r]
        if not rows:
            continue
        print(f"{name:<12}{len(rows):>4}{st.mean(r['段数'] for r in rows):>7.1f}"
              f"{st.mean(r['平均段长'] for r in rows):>10.1f}{st.mean(r['对话行%'] for r in rows):>9.1f}")


if __name__ == "__main__":
    if sys.argv[1:] and sys.argv[1] == "b":
        r118b()
    else:
        doc = P.load()
        r118a(doc)
        r118b()
