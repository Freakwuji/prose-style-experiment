# -*- coding: utf-8 -*-
"""R246–R249 汇总：对抗配方（base/de/stut/combo）的判官胜率。

用法：python -X utf8 code/judge_adv_aggregate.py --json
"""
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
             json.loads((RES / "judge_adv_inputs.json").read_text(encoding="utf-8"))["pairs"]}
    picks = {p["pid"]: p["choice"] for p in
             json.loads((RES / "judge_adv_picks.json").read_text(encoding="utf-8"))["picks"]}
    by = {}
    for pid, p in pairs.items():
        if pid not in picks:
            continue
        w = 1.0 if picks[pid] == p["draft_side"] else (0.5 if picks[pid] == "tie" else 0.0)
        by.setdefault(p["recipe"], []).append(w)
    print("== R247 对抗配方：判官把「机器稿」判为人写的比例")
    out = {}
    for r in ("base", "de", "stut", "combo"):
        v = by.get(r, [])
        if not v:
            continue
        out[r] = {"rate": round(sum(v) / len(v), 3), "n": len(v),
                  "hits": int(round(sum(v)))}
        print("   %-6s %d/%d = %.2f" % (r, int(round(sum(v))), len(v), sum(v) / len(v)))
    if a.json:
        (RES / "judge_adv.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                            encoding="utf-8", newline="")
        print("→ results/judge_adv.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
