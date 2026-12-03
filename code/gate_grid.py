# -*- coding: utf-8 -*-
"""第三十九轮五轮（R196–R200）：z × mid 带的联合网格——筛稿模式的最后一个参数。

plans/146 说「宽 z(2.0) + mid 带 [5,26.67]」可作筛稿，但没给网格。本批把
z 阈值 × mid 带穷举一遍，给出「人写保留率 / 机器混入率 / 插词混入率」三方权衡。

  R196 网格：zlim ∈ {1.645, 1.96, 2.33, 2.58} × 带 ∈ {[5,18], [5,21], [5,26.67]}
  R197 三方通过率（人写 / 机器 / 插词）
  R198 最优筛稿点（人写 ≥ 45% 且插词 ≤ 30%）
  R199 与 v3.4（z 1.645 + [5,18]）对比
  R200 交付 plans/150

用法：python -X utf8 code/gate_grid.py --round all --json
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import conn_split as CS              # noqa: E402
import hard_pack as HP               # noqa: E402
import mid_insert as MI              # noqa: E402
import mix_dose as M                 # noqa: E402
import multi_corpus as MC            # noqa: E402
import z_gate as ZG                  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "gate_grid.json"
ZLIMS = (1.645, 1.96, 2.33, 2.58)
BANDS = ((5.0, 18.0), (5.0, 21.0), (5.0, 26.67))


def passes(texts: list[str], stat: dict, zlim: float, band) -> float:
    n = 0
    for t in texts:
        f = ZG.feats(t)
        z = ZG.zscore(f, stat)
        comp = max(z["o3"], abs(z["sp"]), z["delta"])
        mid = CS.counts(t)["mid_pct"]
        if comp <= zlim and band[0] <= mid <= band[1]:
            n += 1
    return round(100.0 * n / max(len(texts), 1), 1)


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    books = MC.load(20)
    stat = ZG.summarise([ZG.feats(x["human"]) for x in HP.specs()[:200]])
    humans = [t for ts in books.values() for t in ts]
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]
    drafts = HP.c18().get("pool_c18b", [])[:12]
    ins = [MI.apply(t, random.Random(SEED + i)) for i, t in enumerate(drafts)]

    grid = []
    print("== R196/R197 联合网格（人写保留% / 机器混入% / 插词混入%）")
    for band in BANDS:
        for zl in ZLIMS:
            hp = passes(humans, stat, zl, band)
            mp = passes(machines, stat, zl, band)
            ip = passes(ins, stat, zl, band)
            grid.append({"band": list(band), "zlim": zl, "human": hp, "machine": mp, "insert": ip})
            print("   带 [%.1f,%.2f] z≤%.3f → 人写 %5.1f%%｜机器 %5.1f%%｜插词 %5.1f%%"
                  % (band[0], band[1], zl, hp, mp, ip))

    ok = [g for g in grid if g["human"] >= 45.0 and g["insert"] <= 30.0]
    print("\n== R198 可作筛稿的点（人写≥45% 且 插词≤30%）")
    for g in ok:
        print("   带 %s z≤%.3f → 人写 %.1f%%（机器 %.1f%%、插词 %.1f%%）"
              % (g["band"], g["zlim"], g["human"], g["machine"], g["insert"]))
    if not ok:
        print("   无——三者不能同时满足")

    base = next(g for g in grid if g["zlim"] == 1.645 and g["band"] == [5.0, 18.0])
    print("\n== R199 对照 v3.4：人写 %.1f%%｜机器 %.1f%%｜插词 %.1f%%"
          % (base["human"], base["machine"], base["insert"]))
    best = max(grid, key=lambda g: g["human"] - g["machine"] - 0.5 * g["insert"])
    print("   综合最优（保留−混入−0.5×插词）：带 %s z≤%.3f → 人写 %.1f%%"
          % (best["band"], best["zlim"], best["human"]))
    print("\n== R200 交付：结果写入 results/gate_grid.json，结论见 plans/150")
    res = {"r196": grid, "r197": grid, "r198": ok, "r199": {"base": base, "best": best},
           "r200": {"rows": len(grid), "ok": len(ok)}, "meta": {"seed": SEED, "z_limits": ZLIMS,
                                                              "bands": [list(b) for b in BANDS]}}
    if a.json:
        OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/gate_grid.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
