# -*- coding: utf-8 -*-
"""语义判官汇总：把 subagent 返回的 scores 聚合成队列对比 + AUC。

输入：results/semantic_judge_scores.json（{"scores":[{id,fidelity,anaphora,flow,verdict}]}）
      items 的队列来自 results/semantic_judge_inputs.json
输出：results/semantic_judge.json

用法：python -X utf8 code/judge_aggregate.py --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

INP = ROOT / "results" / "semantic_judge_inputs.json"
SCR = ROOT / "results" / "semantic_judge_scores.json"
OUT = ROOT / "results" / "semantic_judge.json"


def auc(hi, lo) -> float:
    if not hi or not lo:
        return 0.0
    win = 0.0
    for a in hi:
        for b in lo:
            win += 1.0 if a > b else (0.5 if a == b else 0.0)
    return round(win / (len(hi) * len(lo)), 3)


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    items = {x["id"]: x["queue"] for x in json.loads(INP.read_text(encoding="utf-8"))["items"]}
    raw = json.loads(SCR.read_text(encoding="utf-8"))["scores"]
    rows = []
    for r in raw:
        q = items.get(r["id"])
        if q is None:
            continue
        comp = (r["fidelity"] + r["anaphora"] + r["flow"]) / 3.0
        rows.append({"id": r["id"], "queue": q, "fid": r["fidelity"], "ana": r["anaphora"],
                     "flow": r["flow"], "comp": round(comp, 3), "pass": r["verdict"] == "pass"})

    print("== 队列对比（%d 条，缺失 %d 条）" % (len(rows), len(items) - len(rows)))
    summary = {}
    for q in ("human", "machine", "cheat"):
        sub = [r for r in rows if r["queue"] == q]
        if not sub:
            continue
        summary[q] = {"n": len(sub),
                      "fid": round(st.mean([r["fid"] for r in sub]), 2),
                      "ana": round(st.mean([r["ana"] for r in sub]), 2),
                      "flow": round(st.mean([r["flow"] for r in sub]), 2),
                      "comp": round(st.mean([r["comp"] for r in sub]), 3),
                      "pass": round(100.0 * sum(1 for r in sub if r["pass"]) / len(sub), 1)}
        s = summary[q]
        print("   %-7s n=%2d｜保真 %.2f｜指代 %.2f｜顺畅 %.2f｜综合 %.3f｜判 pass %5.1f%%"
              % (q, s["n"], s["fid"], s["ana"], s["flow"], s["comp"], s["pass"]))

    get = lambda q: [r["comp"] for r in rows if r["queue"] == q]  # noqa: E731
    aucs = {"human_vs_machine": auc(get("human"), get("machine")),
            "human_vs_cheat": auc(get("human"), get("cheat")),
            "machine_vs_cheat": auc(get("machine"), get("cheat"))}
    print("\n== AUC（综合分）")
    for k, v in aucs.items():
        print("   %-18s %.3f" % (k, v))

    # 判官是否抓住「通过形式闸门的作弊」：这里只报语义判定，不重算形式闸门
    bad = [r for r in rows if r["queue"] == "machine" and r["pass"]]
    print("\n== 判官对机器稿的放行：%d/%d（%.1f%%）"
          % (len(bad), sum(1 for r in rows if r["queue"] == "machine"),
             100.0 * len(bad) / max(1, sum(1 for r in rows if r["queue"] == "machine"))))

    out = {"summary": summary, "auc": aucs, "n": len(rows), "rows": rows,
           "meta": {"judge": "whu-activity/deepseek-flash", "items": len(items)}}
    if a.json:
        OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/semantic_judge.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
