# -*- coding: utf-8 -*-
"""把锦标赛/算子两组输入分配到批次：同一篇稿的对不落在同一批（防重复泄漏）。

输出：
  results/judge_tourn_assign.json  （64 对 → 8 批 × 8 对）
  results/judge_op_assign.json     （36 对 → 6 批 × 6 对）

用法：python -X utf8 code/make_batch_assign.py --json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def assign(pairs_path: Path, key: str, n_batch: int, out_path: Path) -> None:
    pairs = json.loads(pairs_path.read_text(encoding="utf-8"))["pairs"]
    by = {}
    for p in pairs:
        by.setdefault(p[key], []).append(p["pid"])
    batches = [[] for _ in range(n_batch)]
    cursor = 0
    for d in sorted(by):
        for pid in by[d]:
            batches[cursor % n_batch].append(pid)
            cursor += 1
    out = []
    for i, pids in enumerate(batches, 1):
        out.append({"batch": i, "pids": pids})
        print("%s batch %d：%2d 对" % (out_path.stem, i, len(pids)))
    out_path.write_text(json.dumps({"batches": out}, ensure_ascii=False, indent=1),
                        encoding="utf-8", newline="")


def main() -> int:
    assign(ROOT / "results" / "judge_tourn_inputs.json", "draft", 8,
           ROOT / "results" / "judge_tourn_assign.json")
    assign(ROOT / "results" / "judge_op_inputs.json", "draft", 6,
           ROOT / "results" / "judge_op_assign.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
