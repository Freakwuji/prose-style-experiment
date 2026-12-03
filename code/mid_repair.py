# -*- coding: utf-8 -*-
"""第三十轮五轮（R151–R155）：句内承接能不能机械补——把带承接词的人写句换进去。

plans/140 发现：句中连接词是唯一可用的连接词信号（AUC 0.847），但现有配方完全不治它
（c18b 33.3% → 25.0%）。

本批做一个「定向补句内承接」的干预：找出稿里不含句内承接词的句子，用**人写里带承接词的句子**
替换掉，看 mid_pct 与整闸门怎么变。

  R151 c18b 12 篇：缺句内承接的句子有多少
  R152 替换 k=4/8 句：mid_pct 变化
  R153 整闸门（z + mid≥5%）的变化
  R154 与现有配方叠加
  R155 交付 plans/141

用法：python -X utf8 code/mid_repair.py --round all --json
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
import recipe_migrate as RM          # noqa: E402
import z_gate as ZG                  # noqa: E402
from cohesion import CONNECT, hz, split_sents, starts_with  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "mid_repair.json"
Z = ZG.Z
FLOOR = 5.0


def has_mid(s: str) -> bool:
    body = s
    for w in CONNECT:
        if starts_with(s, (w,)):
            body = s[len(w):]
            break
    return any(w in body for w in CONNECT)


def donor_pool() -> list[str]:
    pool = []
    for x in HP.specs():
        for s in split_sents(x["human"]):
            if 8 <= len(hz(s)) <= 40 and has_mid(s):
                pool.append(s)
    return pool


def repair(t: str, k: int, pool: list[str], rng: random.Random) -> str:
    sents = split_sents(t)
    idx = [i for i, s in enumerate(sents) if not has_mid(s) and 8 <= len(hz(s)) <= 40]
    rng.shuffle(idx)
    for i in idx[:k]:
        target = len(hz(sents[i]))
        cands = [s for s in pool if abs(len(hz(s)) - target) <= max(6, target // 3)]
        if cands:
            sents[i] = rng.choice(cands)
    return "".join(sents)


def judge(t: str, stat: dict) -> dict:
    f = ZG.feats(t)
    z = ZG.zscore(f, stat)
    comp = max(z["o3"], abs(z["sp"]), z["delta"])
    mid = CS.counts(t)["mid_pct"]
    return {"z_ok": comp <= Z, "mid_ok": mid >= FLOOR, "both": comp <= Z and mid >= FLOOR,
            "mid": round(mid, 2), "comp": round(comp, 2)}


def r151(drafts: list[str], pool: list[str]) -> dict:
    print("== R151 c18b 12 篇：缺句内承接的句子数")
    res = []
    for t in drafts:
        sents = [s for s in split_sents(t) if 8 <= len(hz(s)) <= 40]
        missing = sum(1 for s in sents if not has_mid(s))
        res.append({"n_sents": len(sents), "missing": missing})
    print("   平均候选句 %.1f 句，其中缺承接 %.1f 句（%.0f%%）"
          % (st.mean([r["n_sents"] for r in res]), st.mean([r["missing"] for r in res]),
             100.0 * sum(r["missing"] for r in res) / max(sum(r["n_sents"] for r in res), 1)))
    print("   供体池（人写带句中承接、8–40 字）：%d 句" % len(pool))
    return {"mean_sents": round(st.mean([r["n_sents"] for r in res]), 1),
            "mean_missing": round(st.mean([r["missing"] for r in res]), 1),
            "pool": len(pool)}


def r152(drafts: list[str], pool: list[str], stat: dict) -> dict:
    print("\n== R152 替换 k 句：mid_pct 变化（12 篇中位）")
    res = {}
    for k in (0, 4, 8):
        texts = [repair(t, k, pool, random.Random(SEED)) for t in drafts]
        mids = [CS.counts(t)["mid_pct"] for t in texts]
        row = {"mid_median": round(st.median(mids), 2),
               "mid_pass": round(100.0 * sum(1 for m in mids if m >= FLOOR) / len(mids), 1)}
        res[str(k)] = row
        print("   k=%d：mid 中位 %5.2f%%｜mid≥5%% 通过 %5.1f%%" % (k, row["mid_median"], row["mid_pass"]))
    return res


def r153(drafts: list[str], pool: list[str], stat: dict) -> dict:
    print("\n== R153 整闸门（z 复合 + mid≥5%）")
    res = {}
    for k in (0, 4, 8):
        texts = [repair(t, k, pool, random.Random(SEED)) for t in drafts]
        rows = [judge(t, stat) for t in texts]
        row = {"z": round(100.0 * sum(1 for r in rows if r["z_ok"]) / len(rows), 1),
               "mid": round(100.0 * sum(1 for r in rows if r["mid_ok"]) / len(rows), 1),
               "both": round(100.0 * sum(1 for r in rows if r["both"]) / len(rows), 1)}
        res[str(k)] = row
        print("   k=%d：z 过 %5.1f%%｜mid 过 %5.1f%%｜双闸门 %5.1f%%" % (k, row["z"], row["mid"], row["both"]))
    return res


def r154(drafts: list[str], pool: list[str], stat: dict) -> dict:
    print("\n== R154 与现有配方叠加（靶向8+合并4 后再补 mid k=8）")
    base = [RM.apply_recipe(t) for t in drafts]
    rows0 = [judge(t, stat) for t in base]
    texts = [repair(t, 8, pool, random.Random(SEED)) for t in base]
    rows1 = [judge(t, stat) for t in texts]
    res = {"recipe_only": round(100.0 * sum(1 for r in rows0 if r["both"]) / len(rows0), 1),
           "recipe_plus_mid": round(100.0 * sum(1 for r in rows1 if r["both"]) / len(rows1), 1),
           "mid_before": round(st.median([r["mid"] for r in rows0]), 2),
           "mid_after": round(st.median([r["mid"] for r in rows1]), 2)}
    print("   配方：双闸门 %.1f%%（mid 中位 %.2f%%）" % (res["recipe_only"], res["mid_before"]))
    print("   配方+补 mid：双闸门 %.1f%%（mid 中位 %.2f%%）"
          % (res["recipe_plus_mid"], res["mid_after"]))
    return res


def r155(r151res, r152res, r153res, r154res) -> dict:
    print("\n== R155 结论")
    gain = r153res["8"]["both"] - r153res["0"]["both"]
    print("   只补 mid（k=8）：双闸门 %.1f%% → %.1f%%（%+.1f 点）"
          % (r153res["0"]["both"], r153res["8"]["both"], gain))
    print("   叠加配方：%.1f%% → %.1f%%（%+.1f 点）"
          % (r154res["recipe_only"], r154res["recipe_plus_mid"],
             r154res["recipe_plus_mid"] - r154res["recipe_only"]))
    print("   → %s" % ("句内承接可机械补，值得进配方" if gain > 0 or r154res["recipe_plus_mid"] > r154res["recipe_only"]
                     else "机械换句补不上 mid，需要真改写"))
    return {"gain_alone": round(gain, 1),
            "gain_on_recipe": round(r154res["recipe_plus_mid"] - r154res["recipe_only"], 1)}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    drafts = HP.c18().get("pool_c18b", [])[:12]
    pool = donor_pool()
    stat = ZG.summarise([ZG.feats(x["human"]) for x in HP.specs()[:200]])
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r151res = r151(drafts, pool)
    r152res = r152(drafts, pool, stat)
    r153res = r153(drafts, pool, stat)
    r154res = r154(drafts, pool, stat)
    r155res = r155(r151res, r152res, r153res, r154res)
    cur.update({"r151": r151res, "r152": r152res, "r153": r153res, "r154": r154res,
                "r155": r155res, "meta": {"seed": SEED, "z": Z, "floor": FLOOR}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/mid_repair.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
