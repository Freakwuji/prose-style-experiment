#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""语料核查（支撑 §4.9 开头那段"前 8 章没有一场人对人交手"的判断）。

把结论落成可复算的 JSON，免得正文里那句"动作密度最高的段落是战报"变成不可追溯的断言。
"""
import json
import re
from pathlib import Path

from metrics import book_chapters, metrics, n_chars

ROOT = Path(__file__).resolve().parent.parent
HUMAN_FIGHT = ["拔剑", "交手", "对砍", "格挡", "过招"]
BODY = ["腕", "臂", "肩", "膝", "靴", "刀", "剑", "鞭", "拳", "掌"]

top = []
for ch, txt in book_chapters():
    for i, line in enumerate(txt.split("\n"), 1):
        p = line.strip()
        if not (150 <= n_chars(p) <= 600):
            continue
        m = metrics(p)
        top.append({"chapter": ch, "line": i, "chars": n_chars(p),
                    "action_per1k": round(m["action_per1k"], 1),
                    "quote_per1k": round(m["quote_per1k"], 1),
                    "has_human_fight_word": any(w in p for w in HUMAN_FIGHT),
                    "body_words": sum(p.count(w) for w in BODY),
                    "head": p[:40]})
top.sort(key=lambda r: -r["action_per1k"])

banned = {}
for w in ("拔剑", "红花", "郑烽"):
    banned[w] = [ch for ch, txt in book_chapters() if w in txt]

out = {"note": "动作密度最高的段落（150–600 字），以及人际交手关键词出现在哪些章",
       "top_action": top[:8],
       "keyword_chapters": banned,
       "n_human_fight_paragraphs": sum(1 for r in top if r["has_human_fight_word"])}
dest = ROOT / "results" / "corpus_probe.json"
dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

for r in out["top_action"]:
    print(f"{r['chapter'][:6]} L{r['line']:4d} action={r['action_per1k']:5.1f} "
          f"human_fight={r['has_human_fight_word']} {r['head']}")
print("关键词出现章:", banned)
print("含人际交手词的段落数:", out["n_human_fight_paragraphs"])
print(f"写入 {dest}")
