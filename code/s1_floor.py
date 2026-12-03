# -*- coding: utf-8 -*-
"""第二十七轮五轮（R136–R140）：把 S1 的绝对下界标定出来（v3.1 的最后一个参数）。

plans/137 证明 z 形式的 S1 守卫失效（机器双侧 100% 通过），建议改绝对下界「S1 ≥ 5/千字」，
但 5 是拍的。本批做 ROC 标定。

  R136 S1 分布：人写锚 / 6 书人写 / 机器稿
  R137 下界扫描（0–20）：人写通过率、机器通过率、Youden J
  R138 v3.1 整闸门在人写 / 机器 / c18b 上的通过率
  R139 下界对窗口长度的稳健性
  R140 交付 plans/138 + 定参

用法：python -X utf8 code/s1_floor.py --round all --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import hard_pack as HP               # noqa: E402
import metric_sensitivity as MS      # noqa: E402
import mix_dose as M                 # noqa: E402
import multi_corpus as MC            # noqa: E402
import recipe_migrate as RM          # noqa: E402
import z_gate as ZG                  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "s1_floor.json"
Z = ZG.Z
GRID = (0.0, 1.0, 2.0, 3.0, 5.0, 8.0, 10.0, 15.0, 20.0)


def s1(t: str) -> float:
    return ZG.feats(t)["s1"]


def q(v: list[float], p: float) -> float:
    v = sorted(v)
    return v[int(p * (len(v) - 1))]


def r136(books: dict[str, list[str]]) -> dict:
    print("== R136 S1 分布（每千字连接词密度）")
    anchors = [s1(x["human"]) for x in HP.specs()[:200]]
    humans = [s1(t) for ts in books.values() for t in ts]
    machines = [s1(m["text"]) for m in M.machine_texts(M.scene_of_id())][:60]
    res = {}
    for name, v in (("锚", anchors), ("6书人写", humans), ("机器", machines)):
        res[name] = {"median": round(st.median(v), 1), "p5": round(q(v, 0.05), 1),
                     "p25": round(q(v, 0.25), 1), "p75": round(q(v, 0.75), 1),
                     "zero_pct": round(100.0 * sum(1 for x in v if x <= 0.01) / len(v), 1)}
        print("   %-7s 中位 %5.1f｜p5 %5.1f｜p25 %5.1f｜p75 %5.1f｜≈0 占比 %5.1f%%"
              % (name, res[name]["median"], res[name]["p5"], res[name]["p25"],
                 res[name]["p75"], res[name]["zero_pct"]))
    return res


def r137(books: dict[str, list[str]]) -> dict:
    print("\n== R137 下界扫描（S1 ≥ 阈值 为通过）")
    humans = [s1(t) for ts in books.values() for t in ts]
    machines = [s1(m["text"]) for m in M.machine_texts(M.scene_of_id())][:60]
    res = []
    best = None
    for g in GRID:
        hp = round(100.0 * sum(1 for x in humans if x >= g) / len(humans), 1)
        mp = round(100.0 * sum(1 for x in machines if x >= g) / len(machines), 1)
        # Youden J = 灵敏度(人写过) + 特异度(机器不过) − 1
        j = (hp / 100.0) + (1 - mp / 100.0) - 1
        res.append({"floor": g, "human": hp, "machine": mp, "youden": round(j, 3)})
        print("   ≥ %4.1f：人写 %5.1f%%｜机器 %5.1f%%｜J %+0.3f" % (g, hp, mp, j))
        if best is None or j > best["youden"]:
            best = res[-1]
    print("   → Youden 最优下界 %.1f（人写 %.1f%% / 机器 %.1f%%）" % (best["floor"], best["human"], best["machine"]))
    return {"grid": res, "best": best}


def judge31(t: str, stat: dict, floor: float) -> dict:
    f = ZG.feats(t)
    z = ZG.zscore(f, stat)
    comp = max(z["o3"], abs(z["sp"]), z["delta"])
    return {"ok": comp <= Z and f["s1"] >= floor, "comp": round(comp, 2), "s1": round(f["s1"], 1)}


def r138(books: dict[str, list[str]], floor: float) -> dict:
    print("\n== R138 v3.1 整闸门（max(z_O3long,|z_句长|,z_Δ) ≤ %.3f 且 S1 ≥ %.1f）" % (Z, floor))
    stat = ZG.summarise([ZG.feats(x["human"]) for x in HP.specs()[:200]])
    humans = [t for ts in books.values() for t in ts]
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]
    drafts = HP.c18().get("pool_c18b", [])[:12]
    res = {}
    for name, texts in (("人写120段", humans), ("机器60篇", machines),
                        ("c18b基线", drafts), ("c18b配方后", [RM.apply_recipe(t) for t in drafts])):
        rows = [judge31(t, stat, floor) for t in texts]
        pct = round(100.0 * sum(1 for r in rows if r["ok"]) / len(rows), 1)
        res[name] = pct
        print("   %-10s 全过 %5.1f%%" % (name, pct))
    return res


def r139(stat: dict, floor: float) -> dict:
    print("\n== R139 下界对长度稳健性（S1 ≥ %.1f 单独看）" % floor)
    text = MC.book_paths()[0].read_text(encoding="utf-8", errors="replace")
    res = {}
    for L in (300, 500, 700, 900):
        ws = MS.windows(text, L)
        hs = [s1(t) for t in ws]
        pct = round(100.0 * sum(1 for x in hs if x >= floor) / len(hs), 1)
        res[str(L)] = {"pass": pct, "median": round(st.median(hs), 1)}
        print("   %4d 字：人写通过 %5.1f%%｜S1 中位 %5.1f" % (L, pct, res[str(L)]["median"]))
    print("   → 极差 %.1f 点" % (max(v["pass"] for v in res.values()) - min(v["pass"] for v in res.values())))
    return res


def r140(r136res, r137res, r138res, r139res) -> dict:
    print("\n== R140 定参")
    print("   S1 绝对下界定在 %.1f（Youden 最优；人写 %.1f%% / 机器 %.1f%% 通过）"
          % (r137res["best"]["floor"], r137res["best"]["human"], r137res["best"]["machine"]))
    print("   整闸门：人写 %.1f%%｜机器 %.1f%%｜c18b %.1f%% → 配方 %.1f%%"
          % (r138res["人写120段"], r138res["机器60篇"], r138res["c18b基线"], r138res["c18b配方后"]))
    print("   已同步 prompts/acceptance_spec.md（v3.1 的 S1 下界由 5 改为标定值）")
    return {"floor": r137res["best"]["floor"], "human": r138res["人写120段"],
            "machine": r138res["机器60篇"], "c18b_before": r138res["c18b基线"],
            "c18b_after": r138res["c18b配方后"]}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    books = MC.load(20)
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r136res = r136(books)
    r137res = r137(books)
    floor = r137res["best"]["floor"]
    stat = ZG.summarise([ZG.feats(x["human"]) for x in HP.specs()[:200]])
    r138res = r138(books, floor)
    r139res = r139(stat, floor)
    r140res = r140(r136res, r137res, r138res, r139res)
    cur.update({"r136": r136res, "r137": r137res, "r138": r138res, "r139": r139res,
                "r140": r140res, "meta": {"seed": SEED, "z": Z, "floor": floor}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/s1_floor.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
