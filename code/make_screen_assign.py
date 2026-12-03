# -*- coding: utf-8 -*-
"""R236b 修设计泄漏：把 96 对分配到 8 个批次，使**同一篇待检稿的 4 对不落在同一批**。

上一版按 pid 顺序切批，每批 12 对=3 篇稿×4 参考，同一篇稿在一批里重复 4 次 →
判官可凭「重复出现的那段就是待检稿」反推答案（于是所有人都输）。本版按 (稿, 参考序号)
轮转分派，每批 12 对、12 篇不同稿。

输出 results/judge_screen_assign.json：{"batches":[{"batch":1,"pids":[...]}]}

用法：python -X utf8 code/make_screen_assign.py --json
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

INP = ROOT / "results" / "judge_screen_inputs.json"
OUT = ROOT / "results" / "judge_screen_assign.json"
N_BATCH = 8


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.parse_args()
    pairs = json.loads(INP.read_text(encoding="utf-8"))["pairs"]
    rng = random.Random(424242)
    batches = [[] for _ in range(N_BATCH)]
    by_draft = {}
    for p in pairs:
        by_draft.setdefault(p["draft"], []).append(p)
    order = sorted(by_draft)
    rng.shuffle(order)
    cursor = 0
    for d in order:
        for q in by_draft[d]:
            batches[cursor % N_BATCH].append(q["pid"])
            cursor += 1
    out = []
    for i, pids in enumerate(batches, 1):
        drafts = {next(p["draft"] for p in pairs if p["pid"] == x) for x in pids}
        out.append({"batch": i, "pids": pids, "n_drafts": len(drafts)})
        print("batch %d：%2d 对、%2d 篇不同稿" % (i, len(pids), len(drafts)))
    OUT.write_text(json.dumps({"batches": out}, ensure_ascii=False, indent=1),
                   encoding="utf-8", newline="")
    print("→ results/judge_screen_assign.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
