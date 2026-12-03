# -*- coding: utf-8 -*-
"""R248 去线索配方：不加噪声，而是按判官自己说的判据**删掉线索**。

判官在前几批里反复给出的机器判据：
  (a) 每句都挂一个可触的物理细节，密度均匀；
  (b) 明喻/通感填充（"像…""仿佛…"）；
  (c) 段末格言式收束（短句点题）。

三个配方（都作用于 c18b 机器稿）：
  thin    随机删 25% 句子（打破均匀密度）
  nosim   删掉含"像/仿佛/如同"的句子（去明喻）
  noaph   删掉段末短句（去格言收束）

每配方 4 篇 × 3 参考 = 12 对；共 36 对。
输出 results/judge_cue_inputs.json：{"pairs":[{pid,A,B,draft_side,recipe,draft}]}

用法：python -X utf8 code/make_cue_inputs.py --json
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
import multi_corpus as MC             # noqa: E402
from cohesion import hz, split_sents  # noqa: E402

SEED = 20261204
OUT = ROOT / "results" / "judge_cue_inputs.json"


def cut(t: str, target: int = 520) -> str:
    out, n = [], 0
    for s in split_sents(t):
        k = len(hz(s))
        if n + k > target and n > 0:
            break
        out.append(s)
        n += k
    return "".join(out)


def r_thin(t: str, rng: random.Random, p: float = 0.25) -> str:
    ss = split_sents(t)
    keep = [s for s in ss if rng.random() > p]
    return "".join(keep) if len(keep) >= max(4, len(ss) // 3) else t


def r_nosim(t: str) -> str:
    ss = [s for s in split_sents(t) if not any(w in s for w in ("像", "仿佛", "如同"))]
    return "".join(ss) if len(ss) >= 4 else t


def r_noaph(t: str) -> str:
    ss = split_sents(t)
    if len(ss) >= 3 and len(hz(ss[-1])) <= 22:
        ss = ss[:-1]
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
            if len(hz(h)) >= 400:
                humans.append(h)
    rng.shuffle(humans)
    refs = humans[:12]

    srcs = [cut(d) for d in HP.c18().get("pool_c18b", [])][:12]
    rng.shuffle(srcs)

    pairs = []
    pid = 0
    for i, base in enumerate(srcs):
        recipe = ("thin", "nosim", "noaph")[i % 3]
        t = {"thin": lambda x: r_thin(x, rng), "nosim": r_nosim, "noaph": r_noaph}[recipe](base)
        for rt in rng.sample(refs, 3):
            pid += 1
            side = rng.random() < 0.5
            pairs.append({"pid": "W%03d" % pid, "A": t if side else rt, "B": rt if side else t,
                          "draft_side": "A" if side else "B", "recipe": recipe,
                          "draft": "c%02d" % (i + 1), "changed": t != base})

    OUT.write_text(json.dumps({"pairs": pairs}, ensure_ascii=False, indent=1),
                   encoding="utf-8", newline="")
    print("wrote %d pairs -> results/judge_cue_inputs.json" % len(pairs))
    for r in ("thin", "nosim", "noaph"):
        sel = [p for p in pairs if p["recipe"] == r]
        print("   %-6s %d 对（改编 %d/%d 篇）"
              % (r, len(sel), len({p["draft"] for p in sel if p["changed"]}),
                 len({p["draft"] for p in sel})))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
