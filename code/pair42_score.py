# -*- coding: utf-8 -*-
"""P3b 配对判官复核计分：判官选中人写的比例。

读 results/pair42/verdicts.json 与 _key.json，算：
  - 命中数（选中人写）
  - 若左右位置平衡，报二项检验 p 值（H0: p=0.5，瞎猜）
  - 与旧结论（0/18）并排

用法：python -X utf8 code/pair42_score.py [--json]
"""
from __future__ import annotations

import json
import sys
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os
OUT = ROOT / "results" / os.environ.get("PAIR_DIR", "pair42")


def binom_p(k: int, n: int, p: float = 0.5) -> float:
    """双侧精确二项检验 p 值。"""
    probs = [comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(n + 1)]
    obs = probs[k]
    return sum(x for x in probs if x <= obs + 1e-12)


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    v = {x["id"]: x for x in json.loads((OUT / "verdicts.json").read_text(encoding="utf-8"))}
    key = json.loads((OUT / "_key.json").read_text(encoding="utf-8"))
    hit, rows = 0, []
    for pid, k in key.items():
        pick = v[pid]["pick"]
        ok = pick == k["human_side"]
        hit += ok
        rows.append({"id": pid, "pick": pick, "human_side": k["human_side"],
                     "hit": ok, "conf": v[pid].get("conf"), "why": v[pid].get("why")})
    n = len(rows)
    p = binom_p(hit, n)
    print("== P3b 配对判官（新 12 对，左右平衡 6/6）")
    print("   %-5s %5s %6s %5s %5s  %s" % ("id", "pick", "人在侧", "命中", "把握", "理由"))
    for r in rows:
        print("   %-5s %5s %6s %5s %5s  %s"
              % (r["id"], r["pick"], r["human_side"], "✓" if r["hit"] else "✗",
                 r["conf"], r["why"]))
    print("\n   命中（选中人写）%d/%d = %.0f%%｜二项检验 p=%.3f" % (hit, n, 100 * hit / n, p))
    print("   对照旧结论：0/18（旧语料的配对判官等同原文检测器，永远选机器稿）")
    verdict = ("判官在这批新语料上**能部分识别**人写（高于瞎猜）" if hit / n > 0.6
               else "判官仍接近瞎猜或反向，旧结论的低命中在新语料上复现")
    print("   判定：%s" % verdict)
    if a.json:
        (OUT / "score.json").write_text(json.dumps(
            {"rows": rows, "hit": hit, "n": n, "p": round(p, 4), "verdict": verdict},
            ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ results/pair42/score.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
