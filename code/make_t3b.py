# -*- coding: utf-8 -*-
"""T3b：同源换句的**位置随机**重做版（12 对，Q52–Q63）。

上一版 T3 的人写侧按对序交替 A/B（i%2），与判官的「交替作答」混淆；本版位置随机。

用法：python -X utf8 code/make_t3b.py --json
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import mid_repair as MR               # noqa: E402
import multi_corpus as MC             # noqa: E402
from cohesion import hz, split_sents  # noqa: E402

SEED = 20261204
OUT = ROOT / "results" / "judge_pair_t3b.json"
TARGET = 520


def cut(t: str, target: int = TARGET) -> str:
    out, n = [], 0
    for s in split_sents(t):
        k = len(hz(s))
        if n + k > target and n > 0:
            break
        out.append(s)
        n += k
    return "".join(out)


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.parse_args()
    rng = random.Random(SEED + 77)
    books = MC.load(20)
    names = sorted(books.keys())
    pool = MR.donor_pool()
    ks = [1, 1, 1, 1, 2, 2, 2, 2, 4, 4, 4, 4]
    pairs = []
    pid = 51
    for i, k in enumerate(ks):
        b = rng.choice(names)
        h = cut(rng.choice(books[b]))
        if len(hz(h)) < 400:
            continue
        m = MR.repair(h, k, pool, random.Random(SEED + 200 + i))
        if m == h:
            continue
        pid += 1
        first = rng.random() < 0.5
        pairs.append({"pid": "Q%02d" % pid, "kind": "T3b_swap%d" % k, "k": k, "book": b,
                      "A": h if first else m, "B": m if first else h,
                      "human_side": "A" if first else "B"})
    OUT.write_text(json.dumps(pairs, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
    hs = [p["human_side"] for p in pairs]
    print("wrote %d pairs -> results/judge_pair_t3b.json（人写侧 A %d / B %d）"
          % (len(pairs), hs.count("A"), hs.count("B")))
    for p in pairs:
        print("   %s k=%d 人写=%s" % (p["pid"], p["k"], p["human_side"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
