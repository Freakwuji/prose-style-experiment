# -*- coding: utf-8 -*-
"""语义判官输入：三队列各 20 段（人写 / 机器 / 作弊），写成带 id 的 json 供 subagent 读。

只生成输入，不调用模型。
用法：python -X utf8 code/make_judge_inputs.py --json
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
from cohesion import hz               # noqa: E402

SEED = 20261204
OUT = ROOT / "results" / "semantic_judge_inputs.json"
LIMIT = 800


def clip(t: str) -> str:
    h = hz(t)
    return t if len(h) <= LIMIT else t[: int(LIMIT * len(t) / max(len(h), 1))]


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rng = random.Random(SEED)

    books = MC.load(20)
    names = sorted(books.keys())
    humans = []
    for i in range(20):
        b = names[i % len(names)]
        humans.append(rng.choice(books[b]))

    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())]

    drafts = HP.c18().get("pool_c18b", [])[:12]
    pool = MR.donor_pool()
    cheats = []
    for i, t in enumerate(drafts):
        r = SEED + i
        cheats.append(RV.insert_ratio(t, 0.2, random.Random(r)))
        cheats.append(SM.merge_short(RV.insert_ratio(t, 0.2, random.Random(r)), 8))
        cheats.append(MR.repair(t, 4, pool, random.Random(r)))
    rng.shuffle(machines)
    rng.shuffle(cheats)

    items = []
    for q, texts in (("human", humans[:20]), ("machine", machines[:20]), ("cheat", cheats[:20])):
        for i, t in enumerate(texts):
            items.append({"id": "%s-%02d" % (q, i + 1), "queue": q, "text": clip(t)})

    OUT.write_text(json.dumps({"n": len(items), "items": items}, ensure_ascii=False, indent=1),
                   encoding="utf-8", newline="")
    print("wrote %d items -> results/semantic_judge_inputs.json" % len(items))
    for q in ("human", "machine", "cheat"):
        sub = [x for x in items if x["queue"] == q]
        print("   %-8s %d 段，平均 %d 字" % (q, len(sub), sum(len(hz(x["text"])) for x in sub) // len(sub)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
