# -*- coding: utf-8 -*-
"""R267 判官绝对分与文风指纹的关系：绝对模式在奖励什么？

把 judge_abs 的 overall/natural 与 style_fingerprint 的统计量做秩相关（Spearman）。
若 natural 与 sent_mean 负相关（句子越短越"自然"）、与 punct_dens 正相关，
就说明绝对模式奖励的是机器的短句+高标点密度画像。

用法：python -X utf8 code/judge_vs_metrics.py --json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def rank(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1
        for t in range(i, j + 1):
            r[order[t]] = avg
        i = j + 1
    return r


def spearman(a, b):
    ra, rb = rank(a), rank(b)
    n = len(a)
    ma, mb = sum(ra) / n, sum(rb) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    da = sum((x - ma) ** 2 for x in ra) ** 0.5
    db = sum((y - mb) ** 2 for y in rb) ** 0.5
    return num / (da * db) if da and db else 0.0


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    fp = {r["aid"]: r for r in
          json.loads((RES / "style_fingerprint.json").read_text(encoding="utf-8"))["rows"]}
    scores = {}
    for f in ("judge_abs_picks_a.json", "judge_abs_picks_b.json"):
        for r in json.loads((RES / f).read_text(encoding="utf-8"))["items"]:
            scores[r["aid"]] = r
    aids = [k for k in scores if k in fp]
    metrics = [k for k in fp[aids[0]] if k not in ("aid", "queue")]
    print("== R267 绝对分 vs 文风指纹（Spearman，n=%d）" % len(aids))
    out = {}
    for dim in ("overall", "natural", "detail"):
        row = {}
        for m in metrics:
            rho = spearman([float(scores[k][dim]) for k in aids],
                           [float(fp[k][m]) for k in aids])
            row[m] = round(rho, 3)
        out[dim] = row
        print("   %-8s " % dim + "｜".join("%s %+.2f" % (m, row[m]) for m in metrics))
    if a.json:
        (RES / "judge_vs_metrics.json").write_text(
            json.dumps({"n": len(aids), "rho": out}, ensure_ascii=False, indent=1),
            encoding="utf-8", newline="")
        print("→ results/judge_vs_metrics.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
