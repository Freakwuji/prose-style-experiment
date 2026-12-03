# -*- coding: utf-8 -*-
"""辅助侧：用词可预测性（surprisal）对比，零成本。

假设 H_p：LLM 判者偏爱**用词更常见/更可预测**的文本（模型自身分布内的「典型」表达）。
若成立，则 R101（模型生成）在背景语料下的平均字符二元组意外度应低于真人刘的选段。
（这与「判者是自己的读者」这一解释一致，也解释了为什么六种内容侧干预都无效。）

做法：用 `作品/刘慈欣小说全合集` 建字符二元组频率表（加 1 平滑），
对每组文本算平均 −log2P(bigram) 与最常用搭配占比。文本自身不计入统计量（同源偏差极小，仍声明）。
"""
from __future__ import annotations

import math
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
CJK = re.compile(r"[\u4e00-\u9fff]")


def bigrams(t: str) -> list[str]:
    s = "".join(CJK.findall(t))
    return [s[i:i + 2] for i in range(len(s) - 1)]


def main() -> None:
    src = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
    base_text = src.read_text(encoding="utf-8", errors="replace")
    cnt = Counter(bigrams(base_text))
    total = sum(cnt.values())
    V = len(cnt)

    def surprisal(t: str) -> tuple[float, float]:
        bs = bigrams(t)
        if not bs:
            return float("nan"), float("nan")
        lp = [-math.log2((cnt.get(b, 0) + 1) / (total + V)) for b in bs]
        top = sum(1 for b in bs if cnt.get(b, 0) > 2000) / len(bs)
        return sum(lp) / len(lp), top

    groups = {
        "R101 s1/s2": [ROOT / "results/samples_r97" / f"s{i}n12.md" for i in (1, 2)],
        "真人 r6 源 s1-s4": [ROOT / "evals/blind/r6/src" / f"s{i}.txt" for i in (1, 2, 3, 4)],
        "N4 s1/s2": [ROOT / "results/eval_texts_h6" / f"n4_s{i}.md" for i in (1, 2)],
        "deepseek r109": [ROOT / "results/samples_r109" / f"base_{i}.md" for i in (1, 2, 3)],
        "qwen r145": [ROOT / "results/samples_r145" / f"qwen38flash_{i}.md" for i in (1, 2, 3)],
        "刘慈欣其余窗口(30)": None,
    }
    print(f"背景：{total} 个二元组，{V} 种\n")
    print(f"{'组':22s} {'平均意外度(bit)':>15s} {'高频搭配占比':>12s}")
    res = {}
    for name, files in groups.items():
        if files is None:
            ws = [p for p in re.split(r"\n+", base_text) if len(CJK.findall(p)) >= 400][:30]
            ss = [surprisal(w) for w in ws]
        else:
            ss = [surprisal(p.read_text(encoding="utf-8")) for p in files if p.exists()]
        if not ss:
            continue
        m = sum(s[0] for s in ss) / len(ss)
        h = sum(s[1] for s in ss) / len(ss)
        res[name] = (m, h)
        print(f"{name:22s} {m:15.3f} {h:12.1%}")
    if "R101 s1/s2" in res and "真人 r6 源 s1-s4" in res:
        d = res["真人 r6 源 s1-s4"][0] - res["R101 s1/s2"][0]
        print(f"\n真人 − R101 意外度差：{d:+.3f} bit（正数=真人更不可预测）")


if __name__ == "__main__":
    main()
