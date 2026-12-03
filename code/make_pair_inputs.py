# -*- coding: utf-8 -*-
"""R226–R230 输入：等长配对 + 盲测 A/B。

30 对：20 对「人写 vs 机器」、10 对「人写 vs 作弊改写」。
每对两段截到同一目标长度（按句边界），随机决定人写在 A 还是 B；不向判官暴露队列。

用法：python -X utf8 code/make_pair_inputs.py --json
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
OUT = ROOT / "results" / "judge_pair_inputs.json"
TARGET = 520                     # 每段目标汉字数


def cut(t: str, target: int = TARGET) -> str:
    """按句累加到不超过 target 个汉字。"""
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
    a = ap.parse_args()
    rng = random.Random(SEED)

    books = MC.load(20)
    names = sorted(books.keys())
    humans = [rng.choice(books[n]) for n in names for _ in range(4)][:24]
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:40]
    drafts = HP.c18().get("pool_c18b", [])[:12]
    pool = MR.donor_pool()
    rng.shuffle(machines)
    rng.shuffle(humans)

    ch = [RV.insert_ratio(drafts[i], 0.2, random.Random(SEED + i)) for i in range(6)]
    ch += [SM.merge_short(RV.insert_ratio(drafts[i], 0.2, random.Random(SEED + i)), 8) for i in range(6)]

    pairs = []
    pid = 0
    for i in range(20):
        h = cut(humans[i % len(humans)])
        m = cut(machines[i % len(machines)])
        if len(hz(h)) < 300 or len(hz(m)) < 300:
            continue
        pid += 1
        human_first = i % 2 == 0
        pairs.append({"pid": "P%02d" % pid, "kind": "H_vs_M",
                      "A": h if human_first else m, "B": m if human_first else h,
                      "human_side": "A" if human_first else "B"})
    for i in range(10):
        h = cut(humans[(i + 3) % len(humans)])
        c = cut(ch[i % len(ch)])
        if len(hz(h)) < 300 or len(hz(c)) < 300:
            continue
        pid += 1
        human_first = i % 2 == 0
        pairs.append({"pid": "P%02d" % pid, "kind": "H_vs_C",
                      "A": h if human_first else c, "B": c if human_first else h,
                      "human_side": "A" if human_first else "B"})

    OUT.write_text(json.dumps({"n": len(pairs), "pairs": pairs}, ensure_ascii=False, indent=1),
                   encoding="utf-8", newline="")
    lens = [len(hz(p["A"])) for p in pairs] + [len(hz(p["B"])) for p in pairs]
    print("wrote %d pairs -> results/judge_pair_inputs.json（每段 %d–%d 汉字，均值 %.0f）"
          % (len(pairs), min(lens), max(lens), sum(lens) / len(lens)))
    print("   H_vs_M %d 对，H_vs_C %d 对"
          % (sum(1 for p in pairs if p["kind"] == "H_vs_M"), sum(1 for p in pairs if p["kind"] == "H_vs_C")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
