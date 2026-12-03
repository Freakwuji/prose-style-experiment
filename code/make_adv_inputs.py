# -*- coding: utf-8 -*-
"""R246 对抗配方输入：给机器稿加「人类噪声」，看能不能把判官的拒识率抬起来。

四个配方（都作用在 c18b 机器稿上，保持语义不变）：
  base   原样（对照）
  de     的/地 混用（人类最常见的语法噪声）
  stut   复词/口吃（"缓缓缓缓"、"只是只是"）
  combo  de + stut + 少量句末标点替换

每配方 3 篇稿 × 3 篇人写参考 = 9 对；共 36 对。
输出 results/judge_adv_inputs.json：{"pairs":[{pid,A,B,draft_side,recipe,draft}]}

用法：python -X utf8 code/make_adv_inputs.py --json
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

import hard_pack as HP                # noqa: E402
import multi_corpus as MC             # noqa: E402
from cohesion import hz, split_sents  # noqa: E402

SEED = 20261204
OUT = ROOT / "results" / "judge_adv_inputs.json"


def cut(t: str, target: int = 520) -> str:
    out, n = [], 0
    for s in split_sents(t):
        k = len(hz(s))
        if n + k > target and n > 0:
            break
        out.append(s)
        n += k
    return "".join(out)


def r_de(t: str, rng: random.Random, rate: float = 0.25) -> str:
    """把一部分「…地+动词」里的地换成 的（人类高频误用）。"""
    return re.sub("地(?=[一-龥])", lambda m: "的" if rng.random() < rate else "地", t)


def r_stut(t: str, rng: random.Random, k: int = 3) -> str:
    """复词口吃：随机挑 k 个双字副词/形容词重复一次。"""
    cand = re.findall("[一-龥]{2}(?=，|。|地)", t)
    cand = [c for c in cand if c not in ("一个", "什么", "自己")]
    if not cand:
        return t
    picks = rng.sample(cand, min(k, len(cand)))
    for c in picks:
        t = t.replace(c, c + c, 1)
    return t


def r_punct(t: str, rng: random.Random, k: int = 2) -> str:
    """句末问号/感叹号与句号互换（人类随手）。"""
    for _ in range(k):
        if "？" in t and rng.random() < 0.5:
            t = t.replace("？", "。", 1)
        elif "！" in t:
            t = t.replace("！", "，", 1)
    return t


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
    refs = humans[:9]

    srcs = [d for d in HP.c18().get("pool_c18b", [])][:12]
    rng.shuffle(srcs)
    srcs = [cut(d) for d in srcs[:12]]

    pairs = []
    pid = 0
    for i, base in enumerate(srcs):
        recipe = ("base", "de", "stut", "combo")[i % 4]
        if recipe == "base":
            t = base
        elif recipe == "de":
            t = r_de(base, rng)
        elif recipe == "stut":
            t = r_stut(base, rng)
        else:
            t = r_punct(r_stut(r_de(base, rng), rng), rng)
        for rt in rng.sample(refs, 3):
            pid += 1
            side = rng.random() < 0.5
            pairs.append({"pid": "V%03d" % pid, "A": t if side else rt, "B": rt if side else t,
                          "draft_side": "A" if side else "B", "recipe": recipe,
                          "draft": "c%02d" % (i + 1), "changed": t != base})

    OUT.write_text(json.dumps({"pairs": pairs}, ensure_ascii=False, indent=1),
                   encoding="utf-8", newline="")
    print("wrote %d pairs -> results/judge_adv_inputs.json" % len(pairs))
    for r in ("base", "de", "stut", "combo"):
        sel = [p for p in pairs if p["recipe"] == r]
        print("   %-6s %d 对（%d 篇稿，改编 %d 篇）"
              % (r, len(sel), len({p["draft"] for p in sel}),
                 len({p["draft"] for p in sel if p["changed"]})))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
