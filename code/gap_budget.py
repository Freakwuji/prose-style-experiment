# -*- coding: utf-8 -*-
"""回访表门的**可加句预算**：在不动任何物品词位置的前提下，这篇正文最多还能加几句？

推导（`plans/207i` §四）：加一句会让**跨越该位置**的所有物品词间隔 +1。
所以可加句数受"每条间隔距离上限 9 还有多少余量"限制：

    预算 = Σ_组 Σ_间隔 max(0, 9 − gap) + Σ_组 max(0, 9 − tail)

这是**严格上界**（假设每次加句都能正好用掉一格余量）。若某件预算≈0，
那么"加短句"在这个件上**根本不可能，与生成能力无关**。

用法：
  python -X utf8 code/gap_budget.py [--arm gen_v9/q] [--json]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import boundary_shift as B                      # noqa: E402  分句口径与主脚本一致

R = ROOT / "results"
SENT_MAX = 9


def budget(text: str, ent: dict) -> tuple[int, int, list[str]]:
    flat = [s for p in text.split("\n") if p.strip() for s in B.split_keep(p)]
    total, tails, detail = 0, 0, []
    for name, pats in ent.items():
        hits = [i for i, s in enumerate(flat) if any(re.search(re.escape(p), s) for p in pats)]
        if not hits:
            continue
        slack = sum(max(0, SENT_MAX - (b - a)) for a, b in zip(hits, hits[1:]))
        tl = max(0, SENT_MAX - (len(flat) - 1 - hits[-1]))
        total += slack
        tails += tl
        if slack + tl:
            detail.append("%s +%d" % (name, slack + tl))
    return total, tails, detail


def main() -> int:
    only = sys.argv[sys.argv.index("--arm") + 1] if "--arm" in sys.argv else None
    dirs = []
    if only:
        dirs = [(only, R / only)]
    else:
        for base in ("gen_v9", "gen_v8"):
            d0 = R / base
            if not d0.exists():
                continue
            for d in sorted(d0.iterdir()):
                if d.is_dir() and (d / "entities.json").exists():
                    dirs.append(("%s/%s" % (base, d.name), d))

    print("%-18s %-6s %5s %5s %7s %7s" % ("臂", "件", "句数", "预算", "其中尾距", "需加句"))
    rows = []
    for name, d in dirs:
        ent = json.loads((d / "entities.json").read_text(encoding="utf-8"))
        for p in sorted(d.glob("*.md")):
            text = p.read_text(encoding="utf-8")
            e = ent.get(p.name, ent)
            tot, tail, det = budget(text, e)
            n = len([s for q in text.split("\n") if q.strip() for s in B.split_keep(q)])
            cjk = sum(B.n_cjk(s) for q in text.split("\n") if q.strip() for s in B.split_keep(q))
            need = round(cjk / 25.63) - n          # 均长降到人类值还要加几句
            rows.append((name, p.stem, n, tot, tail, need))
            print("%-18s %-6s %5d %5d %7d %7d   %s"
                  % (name, p.stem, n, tot, tail, need, " ".join(det[:3])))
    if rows:
        print("\n均值：句数 %.1f ｜ 预算 %.1f ｜ 需加句 %.1f"
              % (sum(r[2] for r in rows) / len(rows), sum(r[3] for r in rows) / len(rows),
                 sum(r[5] for r in rows) / len(rows)))
        lack = [r for r in rows if r[3] < r[5]]
        print("预算 < 需加句 的件：%d / %d（这些件**不可能**在保门前提下把均长降到人类值）"
              % (len(lack), len(rows)))
    if "--json" in sys.argv:
        p = R / "gap_budget.json"
        p.write_text(json.dumps(
            [{"arm": a, "piece": b, "sents": c, "budget": dd, "tail": e, "need": f}
             for a, b, c, dd, e, f in rows], ensure_ascii=False, indent=1),
            encoding="utf-8", newline="")
        print("→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
