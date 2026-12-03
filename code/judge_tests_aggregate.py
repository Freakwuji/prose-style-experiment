# -*- coding: utf-8 -*-
"""R231–R235 控制组汇总。

- T1/T2（两段都是人写，无真值）：看 A/B 分布、平局率（判官是否在「无信号」处也硬分）
- T3（同源换 k 句，有真值）：按 k=1/2/4 看「判出原稿」的命中率与 tie 率（剂量-反应）
- 复测一致性：v2 首测 vs 第二遍

用法：python -X utf8 code/judge_tests_aggregate.py --json [--rerun <picks.json>]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TESTS = ROOT / "results" / "judge_pair_tests.json"
PICKS = ROOT / "results" / "judge_tests_picks.json"
V2 = ROOT / "results" / "judge_pair_picks2.json"
OUT = ROOT / "results" / "judge_tests.json"


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--rerun", default="")
    a = ap.parse_args()
    groups = json.loads(TESTS.read_text(encoding="utf-8"))
    picks = {p["pid"]: p for p in json.loads(PICKS.read_text(encoding="utf-8"))["picks"]}
    res = {}

    print("== T1/T2 两段都是人写（无真值：看判官是否硬分、偏哪侧）")
    for name in ("T1_same_book_hh", "T2_cross_book_hh"):
        rows = [p for p in groups[name] if p["pid"] in picks]
        na = sum(1 for p in rows if picks[p["pid"]]["choice"] == "A")
        nb = sum(1 for p in rows if picks[p["pid"]]["choice"] == "B")
        nt = sum(1 for p in rows if picks[p["pid"]]["choice"] == "tie")
        n = len(rows)
        res[name] = {"n": n, "A": na, "B": nb, "tie": nt,
                     "A_pct": round(100.0 * na / n, 1), "tie_pct": round(100.0 * nt / n, 1)}
        print("   %-18s n=%2d｜A %2d｜B %2d｜tie %2d｜A %5.1f%%｜tie %5.1f%%"
              % (name, n, na, nb, nt, 100.0 * na / n, 100.0 * nt / n))

    print("\n== T3 同源换句（剂量-反应：判出人写原稿的命中率）")
    for kind in ("T3_swap1", "T3_swap2", "T3_swap4"):
        rows = [p for p in groups["T3_same_src_smooth"] if p.get("kind") == kind and p["pid"] in picks]
        if not rows:
            continue
        hit = tie = miss = 0
        for p in rows:
            ch = picks[p["pid"]]["choice"]
            if ch == "tie":
                tie += 1
            elif ch == p["human_side"]:
                hit += 1
            else:
                miss += 1
        n = len(rows)
        res[kind] = {"n": n, "hit": hit, "tie": tie, "miss": miss,
                     "hit_pct": round(100.0 * hit / n, 1), "tie_pct": round(100.0 * tie / n, 1)}
        print("   %-9s n=%2d｜判原稿 %2d｜tie %2d｜判机器 %2d｜命中 %5.1f%%"
              % (kind, n, hit, tie, miss, 100.0 * hit / n))

    # T3b：位置随机的同源换句版（真值在 human_side）
    t3b_path = ROOT / "results" / "judge_pair_t3b.json"
    t3b_picks_path = ROOT / "results" / "judge_tests_picks_t3b.json"
    if t3b_path.exists() and t3b_picks_path.exists():
        t3b = json.loads(t3b_path.read_text(encoding="utf-8"))
        pk = {p["pid"]: p for p in json.loads(t3b_picks_path.read_text(encoding="utf-8"))["picks"]}
        rows = [p for p in t3b if p["pid"] in pk]
        hit = tie = miss = 0
        for p in rows:
            ch = pk[p["pid"]]["choice"]
            if ch == "tie":
                tie += 1
            elif ch == p["human_side"]:
                hit += 1
            else:
                miss += 1
        n = len(rows)
        res["T3b"] = {"n": n, "hit": hit, "tie": tie, "miss": miss,
                      "hit_pct": round(100.0 * hit / max(n, 1), 1)}
        print("\n== T3b 同源换句（位置随机版）：n=%d｜判原稿 %d｜tie %d｜判机器 %d｜命中 %.1f%%"
              % (n, hit, tie, miss, 100.0 * hit / max(n, 1)))
        by_k = {}
        for p in rows:
            by_k.setdefault(p["k"], []).append(pk[p["pid"]]["choice"] == p["human_side"])
        for k in sorted(by_k):
            v = by_k[k]
            print("   k=%d：%d/%d 命中" % (k, sum(v), len(v)))

    if a.rerun:
        first = {p["pid"]: p["choice"] for p in json.loads(V2.read_text(encoding="utf-8"))["picks"]}
        second = {p["pid"]: p["choice"] for p in json.loads(Path(a.rerun).read_text(encoding="utf-8"))["picks"]}
        common = [k for k in first if k in second]
        agree = sum(1 for k in common if first[k] == second[k])
        res["rerun"] = {"n": len(common), "agree": agree,
                        "agree_pct": round(100.0 * agree / max(len(common), 1), 1)}
        print("\n== 复测一致性（v2 首测 vs 第二遍）：%d/%d = %.1f%%"
              % (agree, len(common), 100.0 * agree / max(len(common), 1)))

    if a.json:
        OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/judge_tests.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
