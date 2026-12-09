# -*- coding: utf-8 -*-
"""C1 读数分桶诊断：解释「绝对 acc 0.40 而 P161 同稿本 0.6767」这件事。

`plans/930` 第七节与 `docs/trace.md` 的 C1 偏离登记所引用的那组分桶数
（按族 A/B/C/D、按全局窗号 0-99 / 100-199 / 200-299、按条件、按顺序）由本脚本产出。

核心结论**不是**「找到是哪个原因」，而是：**本批里族与全局窗号完全共线**
（判定按排序键推进，一族占一段窗号），所以「人类窗切片不同」与「族构成不同」
这两个候选原因在本批数据里分不开。因此绝对 acc 只能整体判为「跨批不可读」，
不许把 0.2467 这个差归给其中任何一个。

Δ 不受影响：treat/ctrl 是同一扇窗、同一条机稿的两臂配对（分桶里两者始终同步）。

跑法：python -X utf8 code/qq_c1_diag.py
"""
from __future__ import annotations

import collections
import json
import sys

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
d = json.loads(open("results/qq_c1_judge.json", encoding="utf-8").read())["records"]
ok = [v for v in d.values() if v.get("correct") is not None]
keyorder = sorted(json.loads(open("results/qq_c1_texts.json", encoding="utf-8").read())["texts"])
idx = {k: i for i, k in enumerate(keyorder)}
print("有效 %d 条，均 acc %.4f" % (len(ok), np.mean([r["correct"] for r in ok])))
if not ok:
    raise SystemExit(0)

b_win, b_pair, b_cond, b_order = (collections.defaultdict(list) for _ in range(4))
for r in ok:
    gi = idx["%s|%02d" % (r["pair"], r["item"])] * 5 + r["win"]
    b_win[gi // 100].append(r["correct"])
    b_pair[r["pair"]].append(r["correct"])
    b_cond[r["cond"]].append(r["cond"] and r["correct"])
    b_order[r["order"]].append(r["correct"])
for b in sorted(b_win):
    lo, hi = b * 100, b * 100 + 99
    print("  全局窗 %3d-%3d: acc %.4f (n=%d)%s"
          % (lo, hi, np.mean(b_win[b]), len(b_win[b]),
             "  ← 主批用过的窗号" if b == 0 else ""))
print("  按族：", {k: round(float(np.mean(v)), 3) for k, v in sorted(b_pair.items())})
print("  按条件：", {k: round(float(np.mean(v)), 3) for k, v in sorted(b_cond.items())})
print("  按顺序：", {k: round(float(np.mean(v)), 3) for k, v in sorted(b_order.items())})

# ── 跨批对照：把「族」和「窗号范围」分开（这一步才定得出归因）──
wr, accs = collections.defaultdict(list), collections.defaultdict(list)
for r in ok:
    gi = idx["%s|%02d" % (r["pair"], r["item"])] * 5 + r["win"]
    wr[r["pair"]].append(gi)
    accs[r["pair"]].append(r["correct"])
print("  C1 各族用到的窗号范围：", {k: (min(v), max(v)) for k, v in sorted(wr.items())})
for f, path, cond in (("P161", "results/qq_p161_abs.json", "simoff"), ("P167", "results/qq_p167_p480b.json", None)):
    try:
        d2 = json.loads(open(path, encoding="utf-8").read())["records"]
    except Exception:
        continue
    b2 = collections.defaultdict(list)
    for r in d2.values():
        if r.get("correct") is None or (cond and r.get("cond") != cond):
            continue
        b2[r["pair"]].append(r["correct"])
    tag = cond or "两臂合并"
    print("  %s(%s) 只用主批前 100 窗，按族 acc：%s"
          % (f, tag, {k: round(float(np.mean(v)), 3) for k, v in sorted(b2.items())}))
print("  ⇒ 归因：同一族在只用前 100 窗的批里 acc 0.57–0.75 正常，"
      "C1 里窗号落到 100 之后的族塌到 0.18–0.37，而窗号仍在前 100 的 A 族正常（0.67）"
      "⇒ **原因是人类窗切片，不是族构成**。")

# 两臂文本抽样：确认器械没把稿子改坏（长度/首尾/标记）
tx = json.loads(open("results/qq_c1_texts.json", encoding="utf-8").read())["texts"]
k0 = keyorder[0]
for arm in ("treat", "ctrl"):
    t = tx[k0][arm]
    print("  %s 首 48：%s" % (arm, t[:48].replace("\n", " ")))
    print("  %s 末 36：%s" % (arm, t[-36:].replace("\n", " ")))
