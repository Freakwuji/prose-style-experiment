# -*- coding: utf-8 -*-
"""R256/R257 汇总：纯形式操作与句序剂量反应。

两组都问「哪段更像人写」，draft_side 指**被改动过的那一段**；
因此 rate = 改动段被判为人写的比例：
  0.50 = 判官对改动不敏感；
  <0.50 = 改动被当成机器痕迹（识别出来了）；
  >0.50 = 改动反而更像人。

用法：python -X utf8 code/judge_form_aggregate.py --json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def rate(pairs_file, picks_file, key, groups):
    pairs = {p["pid"]: p for p in json.loads((RES / pairs_file).read_text(encoding="utf-8"))["pairs"]}
    if not (RES / picks_file).exists():
        return None
    picks = {p["pid"]: p["choice"] for p in
             json.loads((RES / picks_file).read_text(encoding="utf-8"))["picks"]}
    by = {}
    for pid, p in pairs.items():
        if pid not in picks:
            continue
        w = 1.0 if picks[pid] == p["draft_side"] else (0.5 if picks[pid] == "tie" else 0.0)
        by.setdefault(p[key], []).append(w)
    return {g: {"hits": int(round(sum(by.get(g, [])))), "n": len(by.get(g, [])),
                "rate": round(sum(by[g]) / len(by[g]), 3) if by.get(g) else None}
            for g in groups if by.get(g)}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    out = {}
    print("== R256 纯形式操作（人写原文 vs 改形式；rate=改动段被判人写）")
    r1 = rate("judge_form_inputs.json", "judge_form_picks.json", "op", ("split", "punct", "order"))
    if r1:
        out["form"] = r1
        for op, v in r1.items():
            print("   %-6s %d/%d = %.2f" % (op, v["hits"], v["n"], v["rate"]))
        tot_h = sum(v["hits"] for v in r1.values())
        tot_n = sum(v["n"] for v in r1.values())
        print("   合计 %d/%d = %.2f" % (tot_h, tot_n, tot_h / tot_n))
        out["form_total"] = {"hits": tot_h, "n": tot_n, "rate": round(tot_h / tot_n, 3)}

    print("\n== R257 句序破坏剂量（k=互换的相邻句对数）")
    r2 = rate("judge_dose_inputs.json", "judge_dose_picks.json", "k", (1, 3, 6))
    if r2:
        out["dose"] = {str(k): v for k, v in r2.items()}
        for k in (1, 3, 6):
            if k in r2:
                print("   k=%d：%d/%d = %.2f" % (k, r2[k]["hits"], r2[k]["n"], r2[k]["rate"]))
    if a.json:
        (RES / "judge_form.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                             encoding="utf-8", newline="")
        print("\n→ results/judge_form.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
