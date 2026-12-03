# -*- coding: utf-8 -*-
"""第三十四轮五轮（R171–R175）：配方总装——挪位 → 靶向8 → 合并4 → 插词（控量）。

前面几批各自验证了一步：靶向8、合并4、挪位、插词。
本批把它们装配起来，并用「插词比例」控量，避免 plans/143 的过冲（22.34% 超出上界）。

  R171 各步单独 + 串联对 mid / 复合分的影响
  R172 插词比例扫描（0/15/30/50/100% 句）→ 落在 [5,18] 的比例
  R173 定稿闸门（z 复合 + mid ∈ [5,18]）通过率
  R174 与作弊参照（换人写句）的差距
  R175 交付 plans/145 + 配方 v1 定稿

用法：python -X utf8 code/recipe_v34.py --round all --json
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
import mid_repair as MR              # noqa: E402
import mid_shift as MSH              # noqa: E402
import rewrite_spec as RSh           # noqa: E402
import short_merge as SM             # noqa: E402
import z_gate as ZG                  # noqa: E402
from cohesion import hz, split_sents  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "recipe_v34.json"
Z = ZG.Z
LO, HI = 5.0, 18.0


def insert_ratio(t: str, ratio: float, rng) -> str:
    sents = split_sents(t)
    idx = [i for i, s in enumerate(sents) if len(hz(s)) >= 10]
    rng.shuffle(idx)
    take = set(idx[:int(len(idx) * ratio)])
    return "".join(MI.insert_one(s, rng) if i in take else s for i, s in enumerate(sents))


def steps(t: str, ratio: float, rng) -> dict:
    rng2 = random.Random(SEED)
    full = insert_ratio(SM.merge_short(RSh.targeted(MSH.apply(t), 8, rng2), 4), ratio, rng)
    return {
        "原始": t,
        "靶向8": RSh.targeted(t, 8, random.Random(SEED)),
        "合并4": SM.merge_short(t, 4),
        "挪位": MSH.apply(t),
        "插词%.0f%%" % (ratio * 100): insert_ratio(t, ratio, rng),
        "全装配": full,
    }


def judge(t: str, stat: dict) -> dict:
    f = ZG.feats(t)
    z = ZG.zscore(f, stat)
    comp = max(z["o3"], abs(z["sp"]), z["delta"])
    mid = CS.counts(t)["mid_pct"]
    return {"z": comp <= Z, "band": LO <= mid <= HI, "mid": round(mid, 2),
            "comp": round(comp, 2), "o3": round(f["o3"], 1)}


def r171(drafts, stat) -> dict:
    print("== R171 各步单独效果（12 篇中位）")
    res = {}
    for name in ("原始", "靶向8", "合并4", "挪位"):
        rows = [judge(steps(t, 0.3, random.Random(SEED))[name], stat) for t in drafts]
        res[name] = {"mid": round(st.median([r["mid"] for r in rows]), 2),
                     "o3": round(st.median([r["o3"] for r in rows]), 1),
                     "z": round(100.0 * sum(1 for r in rows if r["z"]) / len(rows), 1),
                     "band": round(100.0 * sum(1 for r in rows if r["band"]) / len(rows), 1)}
        r = res[name]
        print("   %-5s mid %5.2f%%｜O3long %6.1f｜z过 %5.1f%%｜mid带过 %5.1f%%"
              % (name, r["mid"], r["o3"], r["z"], r["band"]))
    return res


def r172(drafts, stat) -> dict:
    print("\n== R172 插词比例扫描（在「全装配」里）")
    res = {}
    for ratio in (0.0, 0.15, 0.3, 0.5, 1.0):
        rows = [judge(steps(t, ratio, random.Random(SEED))["全装配"], stat) for t in drafts]
        r = {"mid": round(st.median([r2["mid"] for r2 in rows]), 2),
             "band": round(100.0 * sum(1 for r2 in rows if r2["band"]) / len(rows), 1),
             "z": round(100.0 * sum(1 for r2 in rows if r2["z"]) / len(rows), 1)}
        res[str(ratio)] = r
        print("   比例 %4.0f%%：mid 中位 %5.2f%%｜mid带过 %5.1f%%｜z过 %5.1f%%"
              % (ratio * 100, r["mid"], r["band"], r["z"]))
    return res


def r173(drafts, stat) -> dict:
    print("\n== R173 定稿闸门（z 复合 + mid ∈ [5,18]）")
    best = max(r172res_global, key=lambda k: (r172res_global[k]["band"] + r172res_global[k]["z"]))
    rows = []
    for t in drafts:
        j = judge(steps(t, float(best), random.Random(SEED))["全装配"], stat)
        rows.append(j)
    both = round(100.0 * sum(1 for r in rows if r["z"] and r["band"]) / len(rows), 1)
    print("   用比例 %.0f%%：双闸门通过 %5.1f%%" % (float(best) * 100, both))
    return {"ratio": float(best), "both": both}


def r174(drafts, stat) -> dict:
    print("\n== R174 与作弊参照对照（定稿闸门）")
    pool = MR.donor_pool()
    cheat = [MR.repair(t, 4, pool, random.Random(SEED)) for t in drafts]
    rows = [judge(t, stat) for t in cheat]
    cboth = round(100.0 * sum(1 for r in rows if r["z"] and r["band"]) / len(rows), 1)
    print("   换人写句：双闸门 %5.1f%%（mid 中位 %.2f%%）"
          % (cboth, st.median([r["mid"] for r in rows])))
    print("   配方：双闸门 %5.1f%%" % r173res_global["both"])
    print("   差距 %+.1f 点" % (r173res_global["both"] - cboth))
    return {"cheat": cboth, "recipe": r173res_global["both"]}


def r175(r171res, r172res, r173res, r174res) -> dict:
    print("\n== R175 配方 v1 定稿")
    print("   顺序：挪位 → 靶向8 → 合并4 → 插词(比例 %.0f%%)" % (r173res["ratio"] * 100))
    print("   定稿闸门通过 %.1f%%（作弊参照 %.1f%%）" % (r173res["both"], r174res["cheat"]))
    print("   → %s" % ("配方可用（>40%）" if r173res["both"] >= 40 else "仍未达标，需真改写"))
    return {"order": ["挪位", "靶向8", "合并4", "插词"], "ratio": r173res["ratio"],
            "pass": r173res["both"], "cheat": r174res["cheat"]}


r172res_global = {}
r173res_global = {}


def main() -> int:
    global r172res_global, r173res_global
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    drafts = HP.c18().get("pool_c18b", [])[:12]
    stat = ZG.summarise([ZG.feats(x["human"]) for x in HP.specs()[:200]])
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r171res = r171(drafts, stat)
    r172res_global = r172(drafts, stat)
    r173res_global = r173(drafts, stat)
    r174res = r174(drafts, stat)
    r175res = r175(r171res, r172res_global, r173res_global, r174res)
    cur.update({"r171": r171res, "r172": r172res_global, "r173": r173res_global,
                "r174": r174res, "r175": r175res, "meta": {"seed": SEED, "z": Z, "band": [LO, HI]}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/recipe_v34.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
