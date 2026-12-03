# -*- coding: utf-8 -*-
"""R242 双向对照（锦标赛）输入：人写稿与机器稿互相比较，不设固定「参考侧」。

8 人写稿 + 8 机器稿，每稿对 4 个随机对手（对手来自两类），位置随机 → 64 对。
胜率 = 该稿被判「更像人写」的比例；若判官无偏，人写稿 ≈0.5+，机器稿 ≈0.5-。

输出 results/judge_tourn_inputs.json：{"pairs":[{pid,A,B,draft_side,side_of}]}

用法：python -X utf8 code/make_tourn_inputs.py --json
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
OUT = ROOT / "results" / "judge_tourn_inputs.json"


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

    hum = []
    for b in names:
        t = cut(rng.choice(books[b]))
        if len(hz(t)) >= 400:
            hum.append(("h-" + b[:6], t))
    hum = hum[:8]
    mach = [("m-%02d" % (i + 1), cut(x["text"]))
            for i, x in enumerate(M.machine_texts(M.scene_of_id())[:8])]

    drafts = hum + mach
    rng.shuffle(drafts)
    pairs = []
    pid = 0
    for i, (name, t) in enumerate(drafts):
        opps = [d for j, d in enumerate(drafts) if j != i]
        picks = rng.sample(opps, 4)
        for oname, ot in picks:
            pid += 1
            side = rng.random() < 0.5
            pairs.append({"pid": "T%03d" % pid, "A": t if side else ot, "B": ot if side else t,
                          "draft_side": "A" if side else "B",
                          "draft": name, "opp": oname,
                          "draft_q": "human" if name.startswith("h-") else "machine",
                          "opp_q": "human" if oname.startswith("h-") else "machine"})
    OUT.write_text(json.dumps({"pairs": pairs}, ensure_ascii=False, indent=1),
                   encoding="utf-8", newline="")
    print("wrote %d pairs -> results/judge_tourn_inputs.json" % len(pairs))
    print("   人写稿 %d 篇、机器稿 %d 篇，每稿 4 个对手" % (len(hum), len(mach)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
