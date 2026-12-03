# -*- coding: utf-8 -*-
"""配对判官汇总：人写被选中的胜率 / 位置偏差 / 二项检验。

输入：results/judge_pair_inputs.json（pid → kind, human_side）
      results/judge_pair_picks.json（{"picks":[{pid,choice,conf}]}）
输出：results/judge_pair.json

用法：python -X utf8 code/judge_pair_aggregate.py --json
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

INP = ROOT / "results" / "judge_pair_inputs.json"
PCK = ROOT / "results" / "judge_pair_picks.json"
OUT = ROOT / "results" / "judge_pair.json"


def binom_two_sided(k: int, n: int, p: float = 0.5) -> float:
    """精确二项检验（双侧）。"""
    if n == 0:
        return 1.0
    def pmf(i):
        return math.comb(n, i) * (p ** i) * ((1 - p) ** (n - i))
    obs = pmf(k)
    return round(min(1.0, sum(pmf(i) for i in range(n + 1) if pmf(i) <= obs + 1e-12)), 4)


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--inp", default=str(INP))
    ap.add_argument("--picks", default=str(PCK))
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    meta = {p["pid"]: p for p in json.loads(Path(a.inp).read_text(encoding="utf-8"))["pairs"]}
    picks = json.loads(Path(a.picks).read_text(encoding="utf-8"))["picks"]

    rows = []
    for p in picks:
        m = meta.get(p["pid"])
        if not m:
            continue
        hs = m["human_side"]
        ch = p["choice"]
        win = 1.0 if ch == hs else (0.5 if ch == "tie" else 0.0)
        rows.append({"pid": p["pid"], "kind": m["kind"], "human_side": hs, "choice": ch,
                     "conf": p.get("conf", 2), "win": win})

    print("== 配对结果（%d 对，缺失 %d）" % (len(rows), len(meta) - len(rows)))
    out = {}
    for kind in ("H_vs_M", "H_vs_C", "ALL"):
        sub = [r for r in rows if kind == "ALL" or r["kind"] == kind]
        if not sub:
            continue
        n = len(sub)
        non_tie = [r for r in sub if r["choice"] != "tie"]
        acc = sum(1 for r in non_tie if r["choice"] == r["human_side"])
        wr = sum(r["win"] for r in sub) / n
        pv = binom_two_sided(acc, len(non_tie))
        pos_a = [r for r in sub if r["human_side"] == "A"]
        pos_b = [r for r in sub if r["human_side"] == "B"]
        acc_a = sum(r["win"] for r in pos_a) / len(pos_a) if pos_a else 0.0
        acc_b = sum(r["win"] for r in pos_b) / len(pos_b) if pos_b else 0.0
        out[kind] = {"n": n, "ties": n - len(non_tie), "acc": round(100.0 * acc / max(len(non_tie), 1), 1),
                     "win_rate": round(100.0 * wr, 1), "p": pv,
                     "pos_a_win": round(100.0 * acc_a, 1), "pos_b_win": round(100.0 * acc_b, 1)}
        print("   %-8s n=%2d｜平局 %d｜去平局准确率 %5.1f%%｜人写胜率 %5.1f%%｜p=%.4f｜A位胜率 %5.1f%%｜B位胜率 %5.1f%%"
              % (kind, n, out[kind]["ties"], out[kind]["acc"], out[kind]["win_rate"], pv,
                 out[kind]["pos_a_win"], out[kind]["pos_b_win"]))

    print("\n== 判读")
    hm = out.get("H_vs_M", {})
    if hm:
        print("   人机区分：%.1f%%（50%% = 瞎猜）" % hm["win_rate"])
    hc = out.get("H_vs_C", {})
    if hc:
        print("   人 vs 作弊：%.1f%%（应接近 100%%）" % hc["win_rate"])
    res = {"rows": rows, "summary": out, "meta": {"judge": "whu-activity/deepseek-flash",
                                                 "pairs": len(meta), "inp": Path(a.inp).name}}
    if a.json:
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ %s" % Path(a.out).name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
