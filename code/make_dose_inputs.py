# -*- coding: utf-8 -*-
"""R257 句序破坏的剂量反应：互换 1 / 3 / 6 对相邻句，看判官多敏感。

原稿与改后配对（位置随机）；若 k=1 就被识破，说明判官判据里有「句序连贯性」这一维。
6 篇人写窗口 × 3 剂量 = 18 对。
输出 results/judge_dose_inputs.json：{"pairs":[{pid,A,B,draft_side,k,win}]}

用法：python -X utf8 code/make_dose_inputs.py --json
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
OUT = ROOT / "results" / "judge_dose_inputs.json"


def cut(t: str, target: int = 560) -> str:
    out, n = [], 0
    for s in split_sents(t):
        k = len(hz(s))
        if n + k > target and n > 0:
            break
        out.append(s)
        n += k
    return "".join(out)


def swap_k(t: str, k: int) -> str:
    ss = split_sents(t)
    if len(ss) < k + 2:
        return t
    rng = random.Random(SEED + k * 31 + len(ss))
    idx = rng.sample(range(len(ss) - 1), k)
    for i in idx:
        ss[i], ss[i + 1] = ss[i + 1], ss[i]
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
        for k in (1, 3, 6):
            v = swap_k(base, k)
            if v == base:
                continue
            pid += 1
            side = rng.random() < 0.5
            pairs.append({"pid": "G%03d" % pid, "A": v if side else base, "B": base if side else v,
                          "draft_side": "A" if side else "B", "k": k, "win": "w%d" % wi})
    OUT.write_text(json.dumps({"pairs": pairs}, ensure_ascii=False, indent=1),
                   encoding="utf-8", newline="")
    print("wrote %d pairs -> results/judge_dose_inputs.json" % len(pairs))
    for k in (1, 3, 6):
        print("   k=%d：%d 对" % (k, sum(1 for p in pairs if p["k"] == k)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
