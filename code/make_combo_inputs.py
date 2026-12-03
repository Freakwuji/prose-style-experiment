# -*- coding: utf-8 -*-
"""R252 组合配方：去重开场 + 密度抖动 + 禁格言收束（三件事一起做）。

背景（R251）：machine_texts 200 篇里只有 152 个不同开场，30 个开场被 ≥2 篇共用
（最多"林砚把保温杯搁在机柜边缘"5 篇）；bigram jaccard 完全看不见（0/19900 对 ≥0.25），
但判官 cu4 一眼看出「三改同一开场」。所以去重要按**开场模板**去。

配方（全部叠加）：
  1. opening-dedupe：同开场键只留 1 篇；
  2. density jitter：随机删 15–35% 句子（逐稿随机）；
  3. no-aphorism：若末句 ≤22 字则删掉。

输出 results/judge_combo_inputs.json：{"pairs":[{pid,A,B,draft_side,draft}]}

用法：python -X utf8 code/make_combo_inputs.py --json
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import mix_dose as M                  # noqa: E402
import multi_corpus as MC             # noqa: E402
from cohesion import hz, split_sents  # noqa: E402

SEED = 20261204
OUT = ROOT / "results" / "judge_combo_inputs.json"


def cut(t: str, target: int = 520) -> str:
    out, n = [], 0
    for s in split_sents(t):
        k = len(hz(s))
        if n + k > target and n > 0:
            break
        out.append(s)
        n += k
    return "".join(out)


def opening_key(t: str) -> str:
    ss = split_sents(t)
    s = ss[0] if ss else t
    s = re.sub("[0-9０-９一二三四五六七八九十百千零]+", "#", s)
    s = re.sub("[，。！？、；：\\s]", "", s)
    return s[:12]


def render(t: str, rng: random.Random) -> str:
    ss = split_sents(t)
    drop = rng.uniform(0.15, 0.35)
    keep = [s for s in ss if rng.random() > drop]
    if len(keep) < max(4, len(ss) // 2):
        keep = ss
    if len(keep) >= 3 and len(hz(keep[-1])) <= 22:
        keep = keep[:-1]
    return "".join(keep)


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
            if len(hz(h)) >= 400:
                humans.append(h)
    rng.shuffle(humans)
    refs = humans[:12]

    # 1) 按开场键去重
    seen, uniq = {}, []
    for m in M.machine_texts(M.scene_of_id()):
        t = cut(m["text"])
        k = opening_key(t)
        if k in seen:
            continue
        seen[k] = True
        uniq.append(t)
    print("machine_texts 去重开场后：%d 篇（原 200）" % len(uniq))
    rng.shuffle(uniq)
    srcs = uniq[:12]

    pairs = []
    pid = 0
    for i, base in enumerate(srcs):
        t = render(base, rng)
        for rt in rng.sample(refs, 3):
            pid += 1
            side = rng.random() < 0.5
            pairs.append({"pid": "X%03d" % pid, "A": t if side else rt, "B": rt if side else t,
                          "draft_side": "A" if side else "B", "draft": "d%02d" % (i + 1)})

    OUT.write_text(json.dumps({"pairs": pairs}, ensure_ascii=False, indent=1),
                   encoding="utf-8", newline="")
    print("wrote %d pairs -> results/judge_combo_inputs.json" % len(pairs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
