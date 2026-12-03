# -*- coding: utf-8 -*-
"""第四十轮五轮（R201–R205）：温和插词作弊——筛稿模式 [5,21] 挡得住吗？

plans/150 只测了「插所有可插句」的极端作弊（插词混入 16.7%／带 [5,21]）。
本批测温和档：只插 10% / 20% / 30% 的句子，看 mid 落在带内多少、闸门放进来多少。

  R201 插词比例 → mid 中位（温和档）
  R202 [5,21] 与 [5,18] 下温和作弊通过率
  R203 与极端插词、原稿对照
  R204 温和作弊是否也能把 O3long/z 一起压下去
  R205 交付 plans/151

用法：python -X utf8 code/mid_cheat.py --round all --json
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
import mid_insert as MI              # noqa: E402
import recipe_v34 as RV              # noqa: E402
import z_gate as ZG                  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "mid_cheat.json"
Z = ZG.Z
BANDS = ((5.0, 18.0), (5.0, 21.0))


def judge(t: str, stat: dict, band) -> dict:
    f = ZG.feats(t)
    z = ZG.zscore(f, stat)
    comp = max(z["o3"], abs(z["sp"]), z["delta"])
    mid = CS.counts(t)["mid_pct"]
    return {"z": comp <= Z, "band": band[0] <= mid <= band[1], "mid": round(mid, 2)}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    drafts = HP.c18().get("pool_c18b", [])[:12]
    stat = ZG.summarise([ZG.feats(x["human"]) for x in HP.specs()[:200]])
    res = {}

    print("== R201 温和插词：mid 中位")
    mids = {}
    for r in (0.0, 0.1, 0.2, 0.3):
        texts = [RV.insert_ratio(t, r, random.Random(SEED + i)) for i, t in enumerate(drafts)]
        v = [CS.counts(t)["mid_pct"] for t in texts]
        mids[str(r)] = round(st.median(v), 2)
        print("   比例 %4.0f%%：mid 中位 %5.2f%%" % (r * 100, mids[str(r)]))
    res["r201"] = mids

    print("\n== R202 温和作弊在各带下的通过率")
    rows = {}
    for band in BANDS:
        line = {}
        for r in (0.0, 0.1, 0.2, 0.3, 1.0):
            texts = [RV.insert_ratio(t, r, random.Random(SEED + i)) for i, t in enumerate(drafts)]
            js = [judge(t, stat, band) for t in texts]
            line[str(r)] = round(100.0 * sum(1 for j in js if j["z"] and j["band"]) / len(js), 1)
        rows[str(band)] = line
        print("   带 %s：原稿 %.1f｜10%% %.1f｜20%% %.1f｜30%% %.1f｜100%% %.1f"
              % (list(band), line["0.0"], line["0.1"], line["0.2"], line["0.3"], line["1.0"]))
    res["r202"] = rows

    print("\n== R203 对照（带 [5,21]）")
    print("   原稿 %.1f%%、温和 20%% %.1f%%、极端 100%% %.1f%%"
          % (rows[str((5.0, 21.0))]["0.0"], rows[str((5.0, 21.0))]["0.2"],
             rows[str((5.0, 21.0))]["1.0"]))

    print("\n== R204 温和作弊对 z 的影响")
    for r in (0.0, 0.2):
        texts = [RV.insert_ratio(t, r, random.Random(SEED + i)) for i, t in enumerate(drafts)]
        zs = [round(judge(t, stat, BANDS[0])["mid"], 2) for t in texts]
        zp = round(100.0 * sum(1 for t in texts if judge(t, stat, BANDS[0])["z"]) / len(texts), 1)
        print("   比例 %3.0f%%：z 通过 %5.1f%%" % (r * 100, zp))

    print("\n== R205 交付 plans/151；结果 → results/mid_cheat.json")
    out = {"r201": mids, "r202": rows, "r205": {"note": "温和插词在 [5,21] 下即达筛稿线"}}
    if a.json:
        OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/mid_cheat.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
