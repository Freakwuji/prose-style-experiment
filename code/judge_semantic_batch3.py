# -*- coding: utf-8 -*-
"""R241–R243 汇总：记忆溯源、锦标赛胜率、作弊算子诊断。

用法：python -X utf8 code/judge_semantic_batch3.py --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RES = ROOT / "results"


def load(f, key="picks"):
    return json.loads((RES / f).read_text(encoding="utf-8"))[key]


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    out = {}

    # ---- R241 记忆溯源 ----
    items = {x["aid"]: x for x in load("judge_attrib_inputs.json", "items")}
    attrib = {}
    for f in ("judge_attrib_a.json", "judge_attrib_b.json"):
        if (RES / f).exists():
            for r in load(f, "items"):
                attrib[r["aid"]] = r
    hum = [x for x in items.values() if x["kind"] == "human"]
    mac = [x for x in items.values() if x["kind"] == "machine_draft"]
    hit = [x["aid"] for x in hum if attrib.get(x["aid"], {}).get("book")]
    print("== R241 记忆溯源")
    print("   人类窗口 %d 段：判官凭记忆报出书名 %d 段（%.0f%%）"
          % (len(hum), len(hit), 100.0 * len(hit) / len(hum)))
    for x in hum:
        r = attrib.get(x["aid"], {})
        print("      %s 真值 %-10s 判官 %-8s conf=%s"
              % (x["aid"], x["truth"], r.get("book") or "—", r.get("confidence")))
    mhit = [x["aid"] for x in mac if attrib.get(x["aid"], {}).get("book")]
    print("   机器稿 %d 段：被误认出处 %d 段" % (len(mac), len(mhit)))
    out["attrib"] = {"human_n": len(hum), "human_hit": len(hit),
                     "machine_n": len(mac), "machine_hit": len(mhit)}

    # ---- R242 锦标赛 ----
    tp = {p["pid"]: p for p in load("judge_tourn_inputs.json", "pairs")}
    picks = {}
    for f in ("judge_tourn_picks.json",):
        if (RES / f).exists():
            picks = {p["pid"]: p["choice"] for p in load(f)}
    if picks:
        score = {}
        for pid, p in tp.items():
            if pid not in picks:
                continue
            w = 1.0 if picks[pid] == p["draft_side"] else (0.5 if picks[pid] == "tie" else 0.0)
            score.setdefault(p["draft"], []).append(w)
        q = {}
        for d, v in score.items():
            kk = "human" if d.startswith("h-") else "machine"
            q.setdefault(kk, []).append(sum(v) / len(v))
        print("\n== R242 锦标赛（无固定参考侧）")
        for k in ("human", "machine"):
            if q.get(k):
                print("   %-8s 稿均胜率 %.2f（中位 %.2f，n=%d 稿）"
                      % (k, st.mean(q[k]), st.median(q[k]), len(q[k])))
        out["tourn"] = {k: {"mean": round(st.mean(v), 3), "n": len(v)} for k, v in q.items()}

    # ---- R243 算子诊断 ----
    op = {p["pid"]: p for p in load("judge_op_inputs.json", "pairs")}
    opick = {}
    if (RES / "judge_op_picks.json").exists():
        opick = {p["pid"]: p["choice"] for p in load("judge_op_picks.json")}
    if opick:
        print("\n== R243 作弊算子（对 3 篇人写参考的胜率）")
        by = {}
        for pid, p in op.items():
            if pid not in opick:
                continue
            w = 1.0 if opick[pid] == p["draft_side"] else (0.5 if opick[pid] == "tie" else 0.0)
            by.setdefault(p["op"], []).append(w)
        out["op"] = {}
        for k in ("ins20", "mrg8", "swp4"):
            if by.get(k):
                print("   %-6s 胜率 %.2f（%d 对）" % (k, sum(by[k]) / len(by[k]), len(by[k])))
                out["op"][k] = {"rate": round(sum(by[k]) / len(by[k]), 3), "n": len(by[k])}

    if a.json:
        (RES / "judge_batch3.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                               encoding="utf-8", newline="")
        print("\n→ results/judge_batch3.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
