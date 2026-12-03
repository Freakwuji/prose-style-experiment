# -*- coding: utf-8 -*-
"""第四十二轮五轮（R211–R215）：合并强度 × 温和插词——作弊组合的最优点。

plans/152 局限 2：只测合并 4。本批扫合并 2/4/6/8，配插词 20%，找组合最优。

  R211 合并强度对 mid / O3long 的影响
  R212 各强度下的双闸门通过率
  R213 最优强度组合
  R214 与 v3.4 人写基线（30%）对比
  R215 交付 plans/153

用法：python -X utf8 code/merge_strength.py --round all --json
"""
from __future__ import annotations

import json
import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import conn_split as CS              # noqa: E402
import hard_pack as HP               # noqa: E402
import recipe_v34 as RV              # noqa: E402
import short_merge as SM             # noqa: E402
import z_gate as ZG                  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "merge_strength.json"
Z = ZG.Z
BAND = (5.0, 18.0)


def judge(t: str, stat: dict) -> dict:
    f = ZG.feats(t)
    z = ZG.zscore(f, stat)
    comp = max(z["o3"], abs(z["sp"]), z["delta"])
    mid = CS.counts(t)["mid_pct"]
    return {"ok": comp <= Z and BAND[0] <= mid <= BAND[1], "mid": round(mid, 2),
            "o3": round(f["o3"], 1), "z": comp <= Z}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    drafts = HP.c18().get("pool_c18b", [])[:12]
    stat = ZG.summarise([ZG.feats(x["human"]) for x in HP.specs()[:200]])
    res = {}

    print("== R211 合并强度（配插词 20%）")
    rows = {}
    for k in (0, 2, 4, 6, 8):
        texts = [SM.merge_short(RV.insert_ratio(t, 0.2, random.Random(SEED + i)), k)
                 for i, t in enumerate(drafts)]
        js = [judge(t, stat) for t in texts]
        rows[str(k)] = {"mid": round(st.median([j["mid"] for j in js]), 2),
                        "o3": round(st.median([j["o3"] for j in js]), 1),
                        "pass": round(100.0 * sum(1 for j in js if j["ok"]) / len(js), 1)}
        print("   合并 %d：mid 中位 %5.2f%%｜O3long %6.1f｜通过 %5.1f%%"
              % (k, rows[str(k)]["mid"], rows[str(k)]["o3"], rows[str(k)]["pass"]))
    res["r211"] = rows

    best = max(rows.items(), key=lambda kv: kv[1]["pass"])
    print("\n== R212/R213 最优强度：合并 %s（通过 %.1f%%）" % (best[0], best[1]["pass"]))
    res["r213"] = {"merge": int(best[0]), "pass": best[1]["pass"]}

    print("\n== R214 对比人写基线 30.0%（plans/146）")
    print("   组合最优 %.1f%% → 高出 %.1f 点" % (best[1]["pass"], best[1]["pass"] - 30.0))

    print("\n== R215 交付 plans/153")
    if a.json:
        OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/merge_strength.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
