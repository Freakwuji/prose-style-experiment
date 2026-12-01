#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""探查外部语料：刘慈欣小说合集（用于「人写参考语料」与「第二个风格目标」）。

只做探针：结构、规模、编码、以及和本书作者的 6 指标对比。不改动任何既有结果。
"""
import re
from pathlib import Path

from metrics import n_chars, metrics

SRC = Path(r"D:\My World\Fictions\刘慈欣小说全合集-50篇短中长.txt")
RAW = SRC.read_text(encoding="utf-8", errors="replace")
LINES = [l.strip() for l in RAW.replace("\r\n", "\n").split("\n")]

nonempty = [l for l in LINES if l]
para = [l for l in nonempty if len(l) >= 10]
print(f"总字符 {len(RAW)}  行 {len(LINES)}  非空行 {len(nonempty)}  成段行(>=10字) {len(para)}")

# 作品标题候选：独占一行的《…》或 "数字、" 开头
titles = []
for i, l in enumerate(nonempty):
    if re.fullmatch(r"《[^》]{2,30}》", l):
        titles.append((i, l))
    elif re.fullmatch(r"[0-9０-９]{1,3}[、.．]\s*\S{2,30}", l) and len(l) <= 34:
        titles.append((i, l))
print(f"疑似作品标题 {len(titles)} 个，前 12：")
for i, t in titles[:12]:
    print("   ", t)

# 粗略分段：按标题切
bounds = [i for i, _ in titles]
print(f"\n按标题切出 {len(bounds)} 段")

# 抽样：每段取前 3000 字做指标
import statistics as st
sample_metrics = []
for k, b in enumerate(bounds[:30]):
    seg = "\n".join(nonempty[b:b + 120])
    if n_chars(seg) < 500:
        continue
    m = metrics(seg)
    sample_metrics.append(m)

if sample_metrics:
    keys = ("mean_sent_len", "sent_len_cv", "share_le12", "share_gt35", "dash_per1k",
            "quote_per1k", "action_per1k", "ai_word_per1k")
    print("\n抽样作品的指标中位数（n=%d）：" % len(sample_metrics))
    for k in keys:
        vals = [m[k] for m in sample_metrics]
        print(f"  {k:16s} 中位 {st.median(vals):8.3f}   范围 {min(vals):7.3f} – {max(vals):7.3f}")
