# -*- coding: utf-8 -*-
"""通用 A/B 对照：某装置样本目录 vs 基线装置（pool_200），量 Bc/Dc/A + 判决侧指标。

一次跑清「干预有没有用」：
  1) Bc（主指标）：P25/P50/max + 中位数差的置换检验；
  2) Dc/A（防回退）：max 与破门限份数——N15 就是在 Dc 上翻过车；
  3) 判决侧：13 轴在带数中位、全过 H 带份数、顶针 ≤3.5‰ 份数（防止「指标降了、判决变差」）。

用法：
    python -X utf8 code/probe_bc_ab.py --dir samples_bc16 --dev 16            # vs s4/s5 的 n14
    python -X utf8 code/probe_bc_ab.py --dir samples_bc16 --dev 16 --json results/bc16_compare.json
"""
from __future__ import annotations

import argparse
import json
import random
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
SCENE = {"1": "机房", "2": "水厂", "3": "中继站", "4": "病房", "5": "末班车"}


def rows(d: Path, pat: str) -> list[dict]:
    out = []
    for f in sorted(d.glob(pat)):
        t = f.read_text(encoding="utf-8", errors="replace")
        if len(CJK.findall(t)) < 300:
            continue
        r = rates(t)
        ax = G.axes(t)
        out.append({"file": f.name, "n": len(CJK.findall(t)),
                    "Bc": r["Bc"], "Dc": r["Dc"], "A": r["A"],
                    "n13": sum(1 for k in G.ALL_AXES if BAND[k]["p10"] <= ax[k] <= BAND[k]["p90"]),
                    "anad": rate_vf(t)})
    return out


def q(rs: list[dict], key: str) -> str:
    v = sorted(r[key] for r in rs)
    if not v:
        return "—"
    return "%.2f / %.2f / %.2f" % (v[len(v) // 4], v[len(v) // 2], v[-1])


def perm_p(a_: list[float], b_: list[float], seed: int = 2026) -> tuple[float, float]:
    obs = st.median(a_) - st.median(b_)
    pool = a_ + b_
    rnd = random.Random(seed)
    cnt = 0
    for _ in range(4000):
        rnd.shuffle(pool)
        if abs(st.median(pool[:len(a_)]) - st.median(pool[len(a_):])) >= abs(obs):
            cnt += 1
    return obs, (cnt + 1) / 4001.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True, help="新装置样本目录（results 下）")
    ap.add_argument("--dev", required=True, help="新装置号，如 16")
    ap.add_argument("--base-dir", default="pool_200")
    ap.add_argument("--base-dev", default="14")
    ap.add_argument("--scenarios", default="4,5")
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    dnew = ROOT / "results" / a.dir
    dbase = ROOT / "results" / a.base_dir
    res = {"new": "%s (N%s)" % (a.dir, a.dev), "base": "%s (N%s)" % (a.base_dir, a.base_dev)}
    print("Bc/Dc/A 单位：每千汉字；P25 / P50 / max。干预：N%s vs 基线 N%s"
          % (a.dev, a.base_dev))
    print("%-12s %-4s %3s %19s %19s %8s %8s"
          % ("场景", "装置", "n", "Bc", "Dc", "全过带", "顶针≤3.5"))

    for sc in a.scenarios.split(","):
        sc = sc.strip()
        for lab, d, pat in (("新", dnew, "s%sn%s_*.md" % (sc, a.dev)),
                            ("基", dbase, "s%sn%s_*.md" % (sc, a.base_dev))):
            rs = rows(d, pat)
            if not rs:
                continue
            key = "%s/%s" % (sc, lab)
            res[key] = {"n": len(rs), "Bc": [round(r["Bc"], 2) for r in sorted(rs, key=lambda x: x["Bc"])],
                        "Dc_max": round(max(r["Dc"] for r in rs), 2),
                        "Dc_hits": sum(1 for r in rs if r["Dc"] > 3),
                        "A_max": round(max(r["A"] for r in rs), 2),
                        "n13_median": st.median([r["n13"] for r in rs]),
                        "full_pass": sum(1 for r in rs if r["n13"] == 13 and r["anad"] <= 3.5),
                        "anad_ok": sum(1 for r in rs if r["anad"] <= 3.5)}
            print("%-12s %-4s %3d %-19s %-19s %6d/%-3d %10d/%-3d"
                  % (SCENE.get(sc, sc), "N" + (a.dev if lab == "新" else a.base_dev), len(rs),
                     q(rs, "Bc"), q(rs, "Dc"), res[key]["full_pass"], len(rs),
                     res[key]["anad_ok"], len(rs)))

    print("\nBc 中位数差与置换检验（新 − 基）：")
    for sc in a.scenarios.split(","):
        sc = sc.strip()
        an = [r["Bc"] for r in rows(dnew, "s%sn%s_*.md" % (sc, a.dev))]
        ab = [r["Bc"] for r in rows(dbase, "s%sn%s_*.md" % (sc, a.base_dev))]
        if not an or not ab:
            continue
        diff, p = perm_p(an, ab)
        print("  %-8s %+0.2f/千字  p≈%.3f  （n=%d vs %d）" % (SCENE.get(sc, sc), diff, p, len(an), len(ab)))
        res["perm_%s" % sc] = {"median_diff": round(diff, 2), "p": round(p, 3)}

    if a.json:
        (ROOT / a.json).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n→ " + a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
