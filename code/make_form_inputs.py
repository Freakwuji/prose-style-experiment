# -*- coding: utf-8 -*-
"""R256 纯形式操作：在人写文本上改形式，不引入任何本项目的词。

判官能不能看出「形式被改过」？如果连合并/断句/标点/句序都看得出来，
那说明它认的是「文本是否自然生成」，而不是我们的人名世界。

三个算子（全部只在原文内部动，不新增内容）：
  split   把 ≥40 字的长句在最后一个逗号处断成两句（句数变多、节奏变碎）
  punct   把部分「……」「——」换成句号/逗号，并把部分句号改成逗号（语气变化）
  order   相邻两句互换位置（3 处），不增删字

6 篇人写窗口 × 3 算子 = 18 对（原稿 vs 改后，位置随机）。
输出 results/judge_form_inputs.json：{"pairs":[{pid,A,B,draft_side,op,win}]}

用法：python -X utf8 code/make_form_inputs.py --json
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import multi_corpus as MC             # noqa: E402
from cohesion import hz, split_sents  # noqa: E402

SEED = 20261204
OUT = ROOT / "results" / "judge_form_inputs.json"


def cut(t: str, target: int = 560) -> str:
    out, n = [], 0
    for s in split_sents(t):
        k = len(hz(s))
        if n + k > target and n > 0:
            break
        out.append(s)
        n += k
    return "".join(out)


def op_split(t: str) -> str:
    out = []
    for s in split_sents(t):
        if len(hz(s)) >= 40 and "，" in s:
            i = s.rfind("，")
            if 0 < i < len(s) - 4:
                out.append(s[:i] + "。")
                out.append(s[i + 1:])
                continue
        out.append(s)
    return "".join(out)


def op_punct(t: str, rng: random.Random) -> str:
    t = t.replace("……", "。").replace("——", "，")
    ss = split_sents(t)
    out = []
    for s in ss:
        if s.endswith("。") and rng.random() < 0.35:
            out.append(s[:-1] + "，")
        else:
            out.append(s)
    r = "".join(out)
    return r if r != t else t.replace("。", "；", 1)


def op_order(t: str, k: int = 3) -> str:
    ss = split_sents(t)
    n = len(ss)
    if n < 4:
        return t
    idx = list(range(n - 1))
    random.Random(SEED + n).shuffle(idx)
    done = 0
    for i in sorted(idx):
        if i + 1 >= len(ss):
            continue
        ss[i], ss[i + 1] = ss[i + 1], ss[i]
        done += 1
        if done >= k:
            break
    return "".join(ss)


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.parse_args()
    rng = random.Random(SEED)
    books = MC.load(20)
    humans = []
    for b in sorted(books):
        for t in books[b]:
            h = cut(t)
            if len(hz(h)) >= 420:
                humans.append(h)
    rng.shuffle(humans)
    wins = humans[:6]

    pairs = []
    pid = 0
    for wi, base in enumerate(wins, 1):
        for op in ("split", "punct", "order"):
            v = {"split": op_split, "punct": lambda x: op_punct(x, rng),
                 "order": op_order}[op](base)
            if v == base:
                continue
            pid += 1
            side = rng.random() < 0.5
            pairs.append({"pid": "F%03d" % pid, "A": v if side else base, "B": base if side else v,
                          "draft_side": "A" if side else "B", "op": op, "win": "w%d" % wi,
                          "changed": True})
    OUT.write_text(json.dumps({"pairs": pairs}, ensure_ascii=False, indent=1),
                   encoding="utf-8", newline="")
    print("wrote %d pairs -> results/judge_form_inputs.json" % len(pairs))
    for op in ("split", "punct", "order"):
        print("   %-6s %d 对" % (op, sum(1 for p in pairs if p["op"] == op)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
