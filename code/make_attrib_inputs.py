# -*- coding: utf-8 -*-
"""R241 记忆溯源测试输入：判官能否靠记忆认出「已出版原文」的出处？

6 段人类窗口（每本一段）+ 10 段机器稿（对照）。判官只看到正文。
识别率 = 训练数据记忆泄漏强度。

输出 results/judge_attrib_inputs.json：{"items":[{aid,text,truth,kind}]}
用法：python -X utf8 code/make_attrib_inputs.py --json
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import mix_dose as M                  # noqa: E402
import multi_corpus as MC             # noqa: E402
from cohesion import hz, split_sents  # noqa: E402

SEED = 20261204
OUT = ROOT / "results" / "judge_attrib_inputs.json"


def cut(t: str, target: int = 420) -> str:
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

    hum = []
    for b in sorted(books):
        hum.append({"kind": "human", "truth": b, "text": cut(rng.choice(books[b]))})
    mach = []
    for i, m in enumerate([x["text"] for x in M.machine_texts(M.scene_of_id())][:10]):
        mach.append({"kind": "machine_draft", "truth": "gen%d" % i, "text": cut(m)})

    items = hum + mach
    rng.shuffle(items)
    for i, it in enumerate(items, 1):
        it["aid"] = "A%02d" % i
    OUT.write_text(json.dumps({"items": items}, ensure_ascii=False, indent=1),
                   encoding="utf-8", newline="")
    print("wrote %d items -> results/judge_attrib_inputs.json" % len(items))
    for k in ("human", "machine_draft"):
        print("   %-14s %d" % (k, sum(1 for x in items if x["kind"] == k)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
