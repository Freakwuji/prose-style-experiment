# -*- coding: utf-8 -*-
"""第三十三轮五轮（R166–R170）：给 mid 加上界——双边闸门才防「每句塞一个于是」。

plans/143 证明 mid_pct 可被字面满足（插入后 22.34%，人写 10.91%）。本批标定上界。

  R166 人写 mid 分布分位（锚 / 6 书）
  R167 上界扫描：mid ∈ [5, U] 的通过率
  R168 三类稿在双边闸门下的表现（原稿 / 插入稿 / 换人写句稿）
  R169 长度稳健性
  R170 交付 plans/144 + v3.4

用法：python -X utf8 code/mid_band.py --round all --json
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
import metric_sensitivity as MS      # noqa: E402
import mid_insert as MI              # noqa: E402
import mid_repair as MR              # noqa: E402
import mid_shift as MSH              # noqa: E402
import multi_corpus as MC            # noqa: E402
import z_gate as ZG                  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "mid_band.json"
Z = ZG.Z
LO = 5.0
UPS = (12.0, 15.0, 18.0, 20.0, 25.0, 30.0)


def q(v, p):
    v = sorted(v)
    return v[int(p * (len(v) - 1))]


def r166(books) -> dict:
    print("== R166 人写 mid 分位（%）")
    anchors = [CS.counts(x["human"])["mid_pct"] for x in HP.specs()[:200]]
    humans = [CS.counts(t)["mid_pct"] for ts in books.values() for t in ts]
    res = {}
    for name, v in (("锚", anchors), ("6书", humans)):
        res[name] = {p: round(q(v, p), 2) for p in (0.5, 0.75, 0.9, 0.95, 0.99)}
        r = res[name]
        print("   %-4s p50 %5.2f｜p75 %5.2f｜p90 %5.2f｜p95 %5.2f｜p99 %5.2f"
              % (name, r[0.5], r[0.75], r[0.9], r[0.95], r[0.99]))
    return {k: {str(p): v for p, v in d.items()} for k, d in res.items()}


def r167(books, stat) -> dict:
    print("\n== R167 上界扫描（mid ∈ [%.1f, U]）" % LO)
    humans = [t for ts in books.values() for t in ts]
    drafts = HP.c18().get("pool_c18b", [])[:12]
    ins = [MI.apply(t, random.Random(SEED + i)) for i, t in enumerate(drafts)]
    res = []
    for U in UPS:
        hp = round(100.0 * sum(1 for t in humans if LO <= CS.counts(t)["mid_pct"] <= U) / len(humans), 1)
        ip = round(100.0 * sum(1 for t in ins if LO <= CS.counts(t)["mid_pct"] <= U) / len(ins), 1)
        res.append({"upper": U, "human": hp, "insert": ip})
        print("   U=%4.1f：人写 %5.1f%%｜插词稿 %5.1f%%" % (U, hp, ip))
    return {"grid": res}


def r168(drafts, stat) -> dict:
    print("\n== R168 三类稿在双边闸门下（U=18）")
    U = 18.0
    sets = {"原稿": drafts,
            "插词稿": [MI.apply(t, random.Random(SEED + i)) for i, t in enumerate(drafts)],
            "挪位稿": [MSH.apply(t) for t in drafts],
            "换人写句": [MR.repair(t, 4, MR.donor_pool(), random.Random(SEED)) for t in drafts]}
    res = {}
    for name, texts in sets.items():
        rows = []
        for t in texts:
            f = ZG.feats(t)
            z = ZG.zscore(f, stat)
            comp = max(z["o3"], abs(z["sp"]), z["delta"])
            mid = CS.counts(t)["mid_pct"]
            rows.append(comp <= Z and LO <= mid <= U)
        res[name] = round(100.0 * sum(rows) / len(rows), 1)
        print("   %-6s 双闸门通过 %5.1f%%" % (name, res[name]))
    return res


def r169(stat) -> dict:
    print("\n== R169 长度稳健性（mid ∈ [5,18] 的人写通过率）")
    text = MC.book_paths()[0].read_text(encoding="utf-8", errors="replace")
    res = {}
    for L in (300, 500, 700, 900):
        ws = MS.windows(text, L)
        mids = [CS.counts(t)["mid_pct"] for t in ws]
        pct = round(100.0 * sum(1 for m in mids if LO <= m <= 18.0) / len(mids), 1)
        res[str(L)] = {"pass": pct, "median": round(st.median(mids), 2)}
        print("   %4d 字：通过 %5.1f%%｜mid 中位 %5.2f" % (L, pct, res[str(L)]["median"]))
    print("   → 极差 %.1f 点" % (max(v["pass"] for v in res.values()) - min(v["pass"] for v in res.values())))
    return res


def r170(r166res, r167res, r168res, r169res) -> dict:
    print("\n== R170 结论与定参")
    print("   人写 mid p90 = %s%%、p95 = %s%%" % (r166res["6书"]["0.9"], r166res["6书"]["0.95"]))
    print("   建议双边带 [5, 18]：人写通过 %s%%、插词稿 %s%%"
          % (next(g["human"] for g in r167res["grid"] if g["upper"] == 18.0),
             next(g["insert"] for g in r167res["grid"] if g["upper"] == 18.0)))
    print("   三类稿：原稿 %s%%｜插词 %s%%｜挪位 %s%%｜换人写句 %s%%"
          % (r168res["原稿"], r168res["插词稿"], r168res["挪位稿"], r168res["换人写句"]))
    print("   → v3.4：mid ∈ [5, 18]（双边），仍为软目标")
    return {"band": [LO, 18.0], "human": r168res.get("原稿")}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    books = MC.load(20)
    stat = ZG.summarise([ZG.feats(x["human"]) for x in HP.specs()[:200]])
    drafts = HP.c18().get("pool_c18b", [])[:12]
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r166res = r166(books)
    r167res = r167(books, stat)
    r168res = r168(drafts, stat)
    r169res = r169(stat)
    r170res = r170(r166res, r167res, r168res, r169res)
    cur.update({"r166": r166res, "r167": r167res, "r168": r168res, "r169": r169res,
                "r170": r170res, "meta": {"seed": SEED, "z": Z}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/mid_band.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
