# -*- coding: utf-8 -*-
"""R246 分派：36 对 → 6 批 × 6 对，同一篇稿的对不落同批。"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
pairs = json.loads((ROOT / "results" / "judge_adv_inputs.json").read_text(encoding="utf-8"))["pairs"]
by = {}
for p in pairs:
    by.setdefault(p["draft"], []).append(p["pid"])
N = 6
batches = [[] for _ in range(N)]
c = 0
for d in sorted(by):
    for pid in by[d]:
        batches[c % N].append(pid)
        c += 1
out = [{"batch": i + 1, "pids": b} for i, b in enumerate(batches)]
(ROOT / "results" / "judge_adv_assign.json").write_text(
    json.dumps({"batches": out}, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
for b in out:
    print("batch", b["batch"], ",".join(b["pids"]))
