# -*- coding: utf-8 -*-
"""第四十一轮五轮（R206–R210）：温和插词 + 合并——组合作弊能不能再抬一档。

plans/151 的局限 3。组合两个只动句子的操作，看温和档（20% 插词）叠合并后通过率。

  R206 组合后的 mid
  R207 带 [5,18] / [5,21] 下的通过率
  R208 与单独温和插词、单独合并对比
  R209 对 z 的影响
  R210 交付 plans/152

用法：python -X utf8 code/mid_cheat_combo.py --round all --json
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
OUT = ROOT / "results" / "mid_cheat_combo.json"
Z = ZG.Z
BANDS = ((5.0, 18.0), (5.0, 21.0))


def judge(t: str, stat: dict, band) -> dict:
    f = ZG.feats(t)
    z = ZG.zscore(f, stat)
    comp = max(z["o3"], abs(z["sp"]), z["delta"])
    mid = CS.counts(t)["mid_pct"]
    return {"z": comp <= Z, "band": band[0] <= mid <= band[1], "mid": round(mid, 2)}


def combo(t: str, ratio: float, rng) -> str:
    return SM.merge_short(RV.insert_ratio(t, ratio, rng), 4)


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    drafts = HP.c18().get("pool_c18b", [])[:12]
    stat = ZG.summarise([ZG.feats(x["human"]) for x in HP.specs()[:200]])
    rows = {}

    print("== R206 组合（插词 ratio + 合并4）的 mid 中位")
    mids = {}
    for r in (0.0, 0.1, 0.2, 0.3):
        texts = [combo(t, r, random.Random(SEED + i)) for i, t in enumerate(drafts)]
        mids[str(r)] = round(st.median([CS.counts(t)["mid_pct"] for t in texts]), 2)
        print("   比例 %4.0f%%：mid 中位 %5.2f%%" % (r * 100, mids[str(r)]))
    rows["r206"] = mids

    print("\n== R207 组合的通过率")
    for band in BANDS:
        line = {}
        for r in (0.0, 0.1, 0.2, 0.3):
            texts = [combo(t, r, random.Random(SEED + i)) for i, t in enumerate(drafts)]
            js = [judge(t, stat, band) for t in texts]
            line[str(r)] = round(100.0 * sum(1 for j in js if j["z"] and j["band"]) / len(js), 1)
        rows[str(band)] = line
        print("   带 %s：0%% %.1f｜10%% %.1f｜20%% %.1f｜30%% %.1f"
              % (list(band), line["0.0"], line["0.1"], line["0.2"], line["0.3"]))

    print("\n== R208 与单独操作对比（带 [5,18]）")
    b = BANDS[0]
    alone_ins = [RV.insert_ratio(t, 0.2, random.Random(SEED + i)) for i, t in enumerate(drafts)]
    alone_merge = [SM.merge_short(t, 4) for t in drafts]
    both = [combo(t, 0.2, random.Random(SEED + i)) for i, t in enumerate(drafts)]
    p = lambda ts: round(100.0 * sum(1 for t in ts if judge(t, stat, b)["z"] and judge(t, stat, b)["band"]) / len(ts), 1)  # noqa: E731
    print("   只插20%% %.1f｜只合并 %.1f｜组合 %.1f" % (p(alone_ins), p(alone_merge), p(both)))

    print("\n== R209 组合对 z 的影响（插 20%% + 合并）")
    zs = [judge(t, stat, b) for t in both]
    print("   z 通过 %.1f%%" % (100.0 * sum(1 for j in zs if j["z"]) / len(zs)))

    print("\n== R210 交付 plans/152")
    if a.json:
        OUT.write_text(json.dumps({"r206": mids, "r207": {} if not rows else rows},
                                  ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/mid_cheat_combo.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
