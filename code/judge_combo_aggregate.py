# -*- coding: utf-8 -*-
"""R252 汇总：组合配方（去重开场 + 密度抖动 + 禁格言）的判官胜率。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    pairs = {p["pid"]: p for p in
             json.loads((RES / "judge_combo_inputs.json").read_text(encoding="utf-8"))["pairs"]}
    picks = {p["pid"]: p["choice"] for p in
             json.loads((RES / "judge_combo_picks.json").read_text(encoding="utf-8"))["picks"]}
    wins = 0
    n = 0
    by_draft = {}
    for pid, p in pairs.items():
        if pid not in picks:
            continue
        w = 1.0 if picks[pid] == p["draft_side"] else (0.5 if picks[pid] == "tie" else 0.0)
        wins += w
        n += 1
        by_draft.setdefault(p["draft"], []).append(w)
    print("== R252 组合配方：机器稿被判为人写 %d/%d = %.2f" % (int(round(wins)), n,
                                                          wins / n if n else 0.0))
    got = sum(1 for v in by_draft.values() if sum(v) > 0)
    print("   有胜绩的稿：%d/%d 篇" % (got, len(by_draft)))
    out = {"hits": int(round(wins)), "n": n, "rate": round(wins / n, 3) if n else 0.0,
           "drafts_with_win": got, "drafts": len(by_draft)}
    if a.json:
        (RES / "judge_combo.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                              encoding="utf-8", newline="")
        print("→ results/judge_combo.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
