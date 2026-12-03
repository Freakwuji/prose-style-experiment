# -*- coding: utf-8 -*-
"""R231–R235 控制组输入：同书人写↔人写、跨书人写↔人写、同源轻机改。

生成 results/judge_pair_tests.json：
  T1 same_book_hh  —— 同一本书两段人写（期望判官 ≈50%，检验「无信号时是否臆造区分」）
  T2 cross_book_hh —— 不同书两段人写（检验「作者声音」是否被判官当成「人味」）
  T3 same_src_smooth —— 人写 vs 同一段经 merge_short 轻机改（同源，检验轻度机改是否仍被识破）

用法：python -X utf8 code/make_pair_tests.py --json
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
import short_merge as SM              # noqa: E402
from cohesion import hz, split_sents  # noqa: E402

SEED = 20261204
OUT = ROOT / "results" / "judge_pair_tests.json"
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
    rng = random.Random(SEED)
    books = MC.load(20)
    names = sorted(books.keys())

    groups = {"T1_same_book_hh": [], "T2_cross_book_hh": [], "T3_same_src_smooth": []}
    pid = 0

    # T1 同书：同一本书里取两段，随机放 A/B
    for i in range(20):
        b = names[i % len(names)]
        pool = [x for x in books[b] if len(hz(x)) >= 400]
        if len(pool) < 2:
            continue
        a, c = rng.sample(pool, 2)
        a, c = cut(a), cut(c)
        pid += 1
        first = i % 2 == 0
        groups["T1_same_book_hh"].append(
            {"pid": "Q%02d" % pid, "kind": "T1_same_book_hh", "book": b,
             "A": a if first else c, "B": c if first else a})

    # T2 跨书：不同作者两段
    for i in range(20):
        b1, b2 = rng.sample(names, 2)
        a = cut(rng.choice(books[b1]))
        c = cut(rng.choice(books[b2]))
        if len(hz(a)) < 400 or len(hz(c)) < 400:
            continue
        pid += 1
        first = i % 2 == 0
        groups["T2_cross_book_hh"].append(
            {"pid": "Q%02d" % pid, "kind": "T2_cross_book_hh", "book": b1,
             "A": a if first else c, "B": c if first else a})

    # T3 同源机改剂量-反应：人写 vs 同段换 k 句（k=1/2/4，供体取其它书）
    pool = MR.donor_pool()
    ks = [1, 1, 1, 1, 2, 2, 2, 2, 4, 4, 4, 4]
    for i, k in enumerate(ks):
        b = rng.choice(names)
        h = cut(rng.choice(books[b]))
        if len(hz(h)) < 400:
            continue
        m = MR.repair(h, k, pool, random.Random(SEED + 100 + i))
        if m == h:
            continue
        pid += 1
        first = i % 2 == 0
        groups["T3_same_src_smooth"].append(
            {"pid": "Q%02d" % pid, "kind": "T3_swap%d" % k, "book": b, "k": k,
             "A": h if first else m, "B": m if first else h,
             "human_side": "A" if first else "B"})

    OUT.write_text(json.dumps(groups, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
    total = sum(len(v) for v in groups.values())
    print("wrote %d pairs -> results/judge_pair_tests.json" % total)
    for k, v in groups.items():
        print("   %-20s %2d 对" % (k, len(v)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
