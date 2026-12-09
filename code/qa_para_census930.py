# -*- coding: utf-8 -*-
"""**全池段落数普查**（0 calls）：交付池里有多少成品是"整篇一段"？

背景：`plans/930` 的混淆审计发现机器侧若干篇 `段数=1`、`最长段占比=1.0`，
人类侧 8–15 段 ⇒ 判官 acc=1.000 可由此单特征破案。此处统计**全体池**的发生率。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
POOL = ROOT / "results" / "pool_n19"

import qa_adaptive as AD          # noqa: E402
AD.CAP[0] = 60

TAGS = ["a_m2_p1m2", "a_m2_p1m3", "a_mat2_p2", "a_m2_p2m2", "a_m2_p2m3",
        "a_mat2_p3", "a_m2_p3m2", "a_m2_p3m3", "a_mat2_p1"]
rows = []
for t in TAGS:
    d = POOL / t
    if not d.exists():
        continue
    raw1 = pipe1 = n = 0
    for f in sorted(d.glob("m*.md")):
        if "_r2" in f.name or f.stat().st_size <= 200:
            continue
        n += 1
        txt = f.read_text(encoding="utf-8-sig").strip()
        if len([p for p in re.split(r"\n\s*\n|\n", txt) if p.strip()]) == 1:
            raw1 += 1
        piped = AD.pipe(txt)
        if len([p for p in re.split(r"\n\s*\n|\n", piped) if p.strip()]) == 1:
            pipe1 += 1
    rows.append((t, n, raw1, pipe1))
tot_n = sum(r[1] for r in rows)
tot_raw = sum(r[2] for r in rows)
tot_pipe = sum(r[3] for r in rows)
print("=== 整篇一段的发生率（成品经管道后）===")
for t, n, r1, p1 in rows:
    print("  %-12s n=%-3d 原稿一段 %d（%.1f%%）→ 过管道后一段 %d（%.1f%%）"
          % (t, n, r1, 100.0 * r1 / max(n, 1), p1, 100.0 * p1 / max(n, 1)))
print("合计 n=%d：原稿一段 %d（%.1f%%）→ 管道后 %d（%.1f%%）"
      % (tot_n, tot_raw, 100.0 * tot_raw / tot_n, tot_pipe, 100.0 * tot_pipe / tot_n))

hum = [f for f in sorted((POOL / "a_human_pub_3a").glob("*.md"))]
h1 = sum(1 for f in hum if len([p for p in re.split(r"\n\s*\n|\n",
           f.read_text(encoding="utf-8-sig").strip()) if p.strip()]) == 1)
print("人类基准池 a_human_pub_3a：n=%d，整篇一段 %d（%.1f%%）" % (len(hum), h1, 100.0 * h1 / max(len(hum), 1)))
out = {"cells": [{"tag": t, "n": n, "one_para_raw": r1, "one_para_piped": p1} for t, n, r1, p1 in rows],
       "total": {"n": tot_n, "raw": tot_raw, "piped": tot_pipe},
       "human": {"n": len(hum), "one_para": h1}}
(POOL.parent / "qa_pool_paragraph_census.json").write_text(
    __import__("json").dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("→ results/qa_pool_paragraph_census.json")
