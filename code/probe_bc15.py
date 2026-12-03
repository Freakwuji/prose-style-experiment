# -*- coding: utf-8 -*-
"""N15（N14 + 主语三条）对 N14 的对照：Bc 降没降、其它轴与判决有没有被拖坏。

口径纪律（`plans/65`、`plans/89` §5）：
- 每格只有 8 份 ⇒ **只报分布量与「几份里几份」，不报点估计胜负**；
- 与 N14 的 20 份同场景样本比（s4、s5），场景固定、装置为唯一变量；
- 同时报告 13 轴在带数与顶针，防止「Bc 降了但判决变差」被当成改进。

用法：python -X utf8 code/probe_bc15.py [--json]
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G                    # noqa: E402
from defect_axes import CJK, rates       # noqa: E402
from probe_anad_vf import rate_vf        # noqa: E402

BAND = {k: {"p10": v["p10"], "p90": v["p90"]}
        for k, v in json.loads((ROOT / "results" / "gate.json")
                               .read_text(encoding="utf-8"))["bands"]["H"]["stats"].items()}


def rows(d: Path, pat: str) -> list[dict]:
    out = []
    for f in sorted(d.glob(pat)):
        t = f.read_text(encoding="utf-8", errors="replace")
        if len(CJK.findall(t)) < 300:
            continue
        r = rates(t)
        ax = G.axes(t)
        n13 = sum(1 for k in G.ALL_AXES if BAND[k]["p10"] <= ax[k] <= BAND[k]["p90"])
        out.append({"file": f.name, "n": len(CJK.findall(t)),
                    "Bc": r["Bc"], "Dc": r["Dc"], "A": r["A"],
                    "n13": n13, "anad": rate_vf(t)})
    return out


def summ(rs: list[dict], key: str) -> str:
    v = sorted(r[key] for r in rs)
    return "%.2f / %.2f / %.2f" % (v[len(v) // 4], v[len(v) // 2], v[-1]) if v else "—"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    res = {}
    print("每千汉字；Bc 列为 P25 / P50 / max；判据列：全过 H 带份数、顶针 ≤3.5 份数")
    print("%-14s %3s %19s %19s %14s %s"
          % ("组", "n", "Bc", "Dc", "全过 H 带", "顶针≤3.5"))
    for sc, name in (("4", "病房"), ("5", "末班车")):
        for dev, label in (("n14", "N14"), ("n15", "N15")):
            if dev == "n15":
                rs = rows(ROOT / "results/samples_bc15", "s%sn15_*.md" % sc)
            else:
                rs = rows(ROOT / "results/pool_200", "s%sn14_*.md" % sc)
            if not rs:
                continue
            full = sum(1 for r in rs if r["n13"] == 13 and r["anad"] <= 3.5)
            ok_anad = sum(1 for r in rs if r["anad"] <= 3.5)
            res["%s/%s" % (sc, label)] = {
                "n": len(rs), "Bc": [round(r["Bc"], 2) for r in sorted(rs, key=lambda x: x["Bc"])],
                "Dc_max": max(r["Dc"] for r in rs), "A_max": max(r["A"] for r in rs),
                "n13_median": st.median([r["n13"] for r in rs]),
                "full_pass": full, "anad_ok": ok_anad,
                "anad_max": round(max(r["anad"] for r in rs), 2)}
            print("%-14s %3d %-19s %-19s %6d/%-3d %12d/%-3d"
                  % ("%s·%s" % (name, label), len(rs), summ(rs, "Bc"), summ(rs, "Dc"),
                     full, len(rs), ok_anad, len(rs)))

    print("\n逐份 Bc（N15，便于看极端值）：")
    for sc, name in (("4", "病房"), ("5", "末班车")):
        rs = rows(ROOT / "results/samples_bc15", "s%sn15_*.md" % sc)
        n14 = rows(ROOT / "results/pool_200", "s%sn14_*.md" % sc)
        print("  %s  N15 %s   |   N14 %s"
              % (name, " ".join("%.1f" % r["Bc"] for r in rs),
                 " ".join("%.1f" % r["Bc"] for r in n14)))

    # 中位数差的置换检验（n=20 vs 20，只报证据强度，不报「显著/不显著」的二分）
    import random
    print("\n中位数差（N15 − N14）与置换检验 p：")
    for sc, name in (("4", "病房"), ("5", "末班车")):
        a_ = [r["Bc"] for r in rows(ROOT / "results/samples_bc15", "s%sn15_*.md" % sc)]
        b_ = [r["Bc"] for r in rows(ROOT / "results/pool_200", "s%sn14_*.md" % sc)]
        if not a_ or not b_:
            continue
        obs = st.median(a_) - st.median(b_)
        pool = a_ + b_
        rnd = random.Random(2026)
        cnt = 0
        for _ in range(4000):
            rnd.shuffle(pool)
            if abs(st.median(pool[:len(a_)]) - st.median(pool[len(a_):])) >= abs(obs):
                cnt += 1
        print("  %s：中位差 %+0.2f/千字，p≈%.3f（4000 次置换）" % (name, obs, (cnt + 1) / 4001.0))
        res["%s/perm" % sc] = {"median_diff": round(obs, 2), "p": round((cnt + 1) / 4001.0, 3)}

    if a.json:
        (ROOT / "results" / "bc15_compare.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n→ results/bc15_compare.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
