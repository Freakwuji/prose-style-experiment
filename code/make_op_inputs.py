# -*- coding: utf-8 -*-
"""R243 作弊算子诊断输入：三种改写算子各 4 篇，对人写参考 3 篇 → 36 对，带 op 标签。

算子：
  ins20   仅插入（20% 句从别处搬）
  mrg8    合并短句(8) + 插入 20%
  swp4    换掉 4 句

输出 results/judge_op_inputs.json：{"pairs":[{pid,A,B,draft_side,op,draft}]}

用法：python -X utf8 code/make_op_inputs.py --json
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import hard_pack as HP                # noqa: E402
import mid_repair as MR               # noqa: E402
import multi_corpus as MC             # noqa: E402
import recipe_v34 as RV               # noqa: E402
import short_merge as SM              # noqa: E402
from cohesion import hz, split_sents  # noqa: E402

SEED = 20261204
OUT = ROOT / "results" / "judge_op_inputs.json"


def cut(t: str, target: int = 520) -> str:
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
    pool = MR.donor_pool()

    humans = []
    for b in names:
        for t in books[b]:
            h = cut(t)
            if len(hz(h)) >= 400:
                humans.append((b, h))
    rng.shuffle(humans)
    refs = humans[:24]
    srcs = [d for d in HP.c18().get("pool_c18b", [])][:12]
    rng.shuffle(srcs)

    ops = []
    for i, d in enumerate(srcs):
        op = ("ins20", "mrg8", "swp4")[i % 3]
        if op == "ins20":
            t = RV.insert_ratio(d, 0.2, random.Random(SEED + i))
        elif op == "mrg8":
            t = SM.merge_short(RV.insert_ratio(d, 0.2, random.Random(SEED + i)), 8)
        else:
            t = MR.repair(d, 4, pool, random.Random(SEED + i))
        ops.append({"op": op, "draft": "c%02d" % (i + 1), "text": cut(t)})

    pairs = []
    pid = 0
    for it in ops:
        for rb, rt in rng.sample(refs, 3):
            pid += 1
            side = rng.random() < 0.5
            pairs.append({"pid": "O%03d" % pid, "A": it["text"] if side else rt,
                          "B": rt if side else it["text"],
                          "draft_side": "A" if side else "B",
                          "op": it["op"], "draft": it["draft"]})
    OUT.write_text(json.dumps({"pairs": pairs}, ensure_ascii=False, indent=1),
                   encoding="utf-8", newline="")
    print("wrote %d pairs -> results/judge_op_inputs.json" % len(pairs))
    for op in ("ins20", "mrg8", "swp4"):
        print("   %-6s %d 篇稿 / %d 对" % (op, sum(1 for o in ops if o["op"] == op),
                                          sum(1 for p in pairs if p["op"] == op)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
