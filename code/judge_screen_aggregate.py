# -*- coding: utf-8 -*-
"""R236–R239 成对筛查协议汇总：每篇稿 4 参考对的「更像人写」胜率。

输入：results/judge_screen_inputs.json、results/judge_screen_picks.json
输出：results/judge_screen.json

用法：python -X utf8 code/judge_screen_aggregate.py --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

INP = ROOT / "results" / "judge_screen_inputs.json"
PCK = ROOT / "results" / "judge_screen_picks.json"
OUT = ROOT / "results" / "judge_screen.json"


def auc(hi, lo) -> float:
    if not hi or not lo:
        return 0.0
    w = 0.0
    for a in hi:
        for b in lo:
            w += 1.0 if a > b else (0.5 if a == b else 0.0)
    return round(w / (len(hi) * len(lo)), 3)


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--picks", default=str(PCK))
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    pairs = json.loads(INP.read_text(encoding="utf-8"))["pairs"]
    picks = {p["pid"]: p for p in json.loads(Path(a.picks).read_text(encoding="utf-8"))["picks"]}

    per = {}
    for p in pairs:
        pk = picks.get(p["pid"])
        if not pk:
            continue
        win = 1.0 if pk["choice"] == p["draft_side"] else (0.5 if pk["choice"] == "tie" else 0.0)
        d = per.setdefault(p["draft"], {"queue": p["queue"], "wins": []})
        d["wins"].append(win)

    drafts = {k: {"queue": v["queue"], "rate": round(sum(v["wins"]) / len(v["wins"]), 3),
                  "n": len(v["wins"])} for k, v in per.items()}
    print("== 每篇稿胜率（vs 4 篇人写参考）")
    by_q = {}
    for k in sorted(drafts):
        d = drafts[k]
        by_q.setdefault(d["queue"], []).append(d["rate"])
        print("   %-9s %-7s 胜率 %.2f（n=%d）" % (k, d["queue"], d["rate"], d["n"]))

    print("\n== 队列汇总")
    out = {}
    for q, v in by_q.items():
        out[q] = {"n_drafts": len(v), "mean": round(st.mean(v), 3),
                  "median": round(st.median(v), 3), "min": min(v), "max": max(v)}
        print("   %-8s 稿数 %2d｜均 %.2f｜中位 %.2f｜区间 [%.2f, %.2f]"
              % (q, len(v), out[q]["mean"], out[q]["median"], out[q]["min"], out[q]["max"]))

    h = by_q.get("human", [])
    m = by_q.get("machine", [])
    c = by_q.get("cheat", [])
    out["auc"] = {"human_vs_machine": auc(h, m), "human_vs_cheat": auc(h, c),
                  "machine_vs_cheat": auc(m, c)}
    print("\n== AUC（稿级胜率）")
    for k, v in out["auc"].items():
        print("   %-18s %.3f" % (k, v))

    sweep = {}
    for thr in (0.01, 0.25, 0.5, 0.75):
        sweep[str(thr)] = {}
        for q in ("human", "machine", "cheat"):
            v = by_q.get(q, [])
            sweep[str(thr)][q] = round(100.0 * sum(1 for x in v if x >= thr) / len(v), 1) if v else 0.0
        print("   阈值 %.2f：人写 %.1f%%｜机器 %.1f%%｜作弊 %.1f%%"
              % (thr, sweep[str(thr)]["human"], sweep[str(thr)]["machine"], sweep[str(thr)]["cheat"]))
    out["sweep"] = sweep
    print()

    if h:
        thr = sorted(h)[max(0, int(0.1 * (len(h) - 1)))]
        pr = {}
        for q in ("human", "machine", "cheat"):
            v = by_q.get(q, [])
            pr[q] = round(100.0 * sum(1 for x in v if x >= thr) / len(v), 1) if v else 0.0
        out["threshold"] = {"thr": round(thr, 3), "pass": pr}
        print("\n== 阈值 = 人写稿 p10（%.2f）下的通过率：人写 %.1f%%｜机器 %.1f%%｜作弊 %.1f%%"
              % (thr, pr["human"], pr["machine"], pr["cheat"]))

    out["drafts"] = drafts
    if a.json:
        Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/judge_screen.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
