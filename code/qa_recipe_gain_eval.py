# -*- coding: utf-8 -*-
"""`plans/484`：基线扩到 n=360，给 `A73` 的配方增益补功效。"""
from __future__ import annotations

import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS      # noqa: E402

EDGE_LO, EDGE_HI = 39.13, 78.26
SC = 3


def load(tags):
    rows = []
    for t in tags:
        d = ROOT / "results" / "pool_n19" / t
        rows += [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % SC))]
    return rows


def rates(rows):
    n = len(rows)
    clean = [r for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0]
    strict = [r for r in clean if EDGE_LO <= r["O3c"] <= EDGE_HI]
    return {"n": n, "med": st.median([r["len"] for r in rows]),
            "c3": sum(1 for r in rows if r["C3"] != 0) / n,
            "clean": len(clean) / n, "strict": len(strict) / n}


def mde_prop(pa, na, pb, nb):
    return 2.8 * math.sqrt(pa * (1 - pa) / na + pb * (1 - pb) / nb)


def main() -> int:
    old = rates(load(["a_q4_s3_c"]))
    new = rates(load(["a_q4_s3_c_b2"]))
    pool = rates(load(["a_q4_s3_c", "a_q4_s3_c_b2"]))
    rx = rates(load(["a_q4_s3_cg24", "a_q4_s3_cg24_rep"]))

    print("%-30s %4s %7s %7s %8s %8s" % ("臂", "n", "中位", "C3", "干净稿", "严格率"))
    for name, r in (("state@1200 老批", old), ("state@1200 新批", new),
                    ("state@1200 合并", pool), ("conn1g@2400 合并", rx)):
        print("%-30s %4d %7.1f %6.1f%% %7.1f%% %7.1f%%"
              % (name, r["n"], r["med"], 100 * r["c3"], 100 * r["clean"], 100 * r["strict"]))

    print("\n—— J1/J3/J4/J5：新批可复现性 ——")
    print("J1 严格率 新批 %.1f%%（老批 %.1f%%，容差 28.3±8pp = [20.3, 36.3]）⇒ %s"
          % (100 * new["strict"], 100 * old["strict"],
             "成立" if 0.203 <= new["strict"] <= 0.363 else "**未成立**"))
    print("J3 干净稿 新批 %.1f%%（容差 51.7±8pp = [43.7, 59.7]）⇒ %s"
          % (100 * new["clean"], "成立" if 0.437 <= new["clean"] <= 0.597 else "**未成立**"))
    print("J4 C3 新批 %.1f%%（容差 25.8±10pp = [15.8, 35.8]）⇒ %s"
          % (100 * new["c3"], "成立" if 0.158 <= new["c3"] <= 0.358 else "**未成立**"))
    print("J5 中位 新批 %.1f（容差 716.5±50 = [666.5, 766.5]）⇒ %s"
          % (new["med"], "成立" if 666.5 <= new["med"] <= 766.5 else "**未成立**"))

    d = rx["strict"] - pool["strict"]
    m = mde_prop(rx["strict"], rx["n"], pool["strict"], pool["n"])
    se = m / 2.8
    z = d / se
    print("\n—— J2：配方增益（合并基线 n=%d vs 配方 n=%d）——" % (pool["n"], rx["n"]))
    print("严格率 %.1f%% vs %.1f%% ⇒ Δ %+.1fpp，MDE %.1fpp，z %+.2f ⇒ %s"
          % (100 * pool["strict"], 100 * rx["strict"], 100 * d, 100 * m, z,
             "成立（过线）" if (d >= 0.10 and z > 1) else "**未能证明**"))
    print("（只算 J2 的 z，不含多重比较校正；本批只判一条主判据）")

    (ROOT / "results" / "qa_recipe_gain_eval.json").write_text(
        json.dumps({"old": old, "new": new, "pool": pool, "recipe": rx,
                    "delta": d, "mde": m, "z": z}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_recipe_gain_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
