# -*- coding: utf-8 -*-
"""R236 成对筛查协议输入：每篇待检稿 vs 4 篇人写参考，位置随机。

待检稿 24 篇：人写 8、机器 8、作弊 8（c18b 改写：插词20% / 合并8+插20% / 换4句）。
参考 4 篇/稿，全部取自人写窗口（与待检稿不同书），
判官只看到 A/B 两段，不知道哪段是待检稿。

输出 results/judge_screen_inputs.json：{"pairs":[{pid, draft, ref_book, A, B, draft_side}]}

用法：python -X utf8 code/make_screen_inputs.py --json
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
import mix_dose as M                  # noqa: E402
import multi_corpus as MC             # noqa: E402
import recipe_v34 as RV               # noqa: E402
import short_merge as SM              # noqa: E402
from cohesion import hz, split_sents  # noqa: E402

SEED = 20261204
OUT = ROOT / "results" / "judge_screen_inputs.json"
TARGET = 520
N_REFS = 4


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

    pool = MR.donor_pool()
    man = [m["text"] for m in M.machine_texts(M.scene_of_id())][:8]
    drafts = HP.c18().get("pool_c18b", [])[:8]
    chs = []
    for i, d in enumerate(drafts):
        chs.append(RV.insert_ratio(d, 0.2, random.Random(SEED + i)))
        chs.append(SM.merge_short(RV.insert_ratio(d, 0.2, random.Random(SEED + i)), 8))
        chs.append(MR.repair(d, 4, pool, random.Random(SEED + i)))
    rng.shuffle(chs)
    chs = chs[:8]

    humans = []
    for b in names:
        for t in books[b]:
            if len(hz(cut(t))) >= 400:
                humans.append((b, cut(t)))
    rng.shuffle(humans)
    hum8 = humans[:8]
    refs_pool = humans[8:]

    items = []
    pid = 0
    for queue, texts in (("human", [h[1] for h in hum8]),
                         ("machine", [cut(t) for t in man]),
                         ("cheat", [cut(t) for t in chs])):
        for i, t in enumerate(texts):
            if len(hz(t)) < 300:
                continue
            refs = rng.sample(refs_pool, N_REFS)
            for j, (rb, rt) in enumerate(refs):
                pid += 1
                side = rng.random() < 0.5
                items.append({"pid": "S%03d" % pid, "draft": "%s-%02d" % (queue, i + 1),
                              "queue": queue, "ref_book": rb,
                              "A": t if side else rt, "B": rt if side else t,
                              "draft_side": "A" if side else "B"})

    OUT.write_text(json.dumps({"n": len(items), "pairs": items}, ensure_ascii=False, indent=1),
                   encoding="utf-8", newline="")
    print("wrote %d pairs -> results/judge_screen_inputs.json" % len(items))
    for q in ("human", "machine", "cheat"):
        print("   %-8s %d 对（%d 篇稿 × %d 参考）"
              % (q, sum(1 for x in items if x["queue"] == q),
                 sum(1 for x in items if x["queue"] == q) // N_REFS, N_REFS))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
