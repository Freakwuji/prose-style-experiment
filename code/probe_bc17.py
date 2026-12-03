# -*- coding: utf-8 -*-
"""N17 修复式压 Bc 的成对读数：同一篇 N14 原文 → 修复稿，前后比。

成对设计（比 N15/N16 的组间比较更强）：同一份文本，修复前 vs 修复后，量
  Bc（主）、Dc/A（防回退）、顶针 anad、13 轴在带数；
外加两项「编辑是否越界」的守卫：
  - 汉字数变化率（应接近 1）；
  - 字符相似度 difflib ratio（应高；低说明它重写了内容，读数不可信）。

只报分布与符号检验（几份降、几份升），不报「显著」。

用法：python -X utf8 code/probe_bc17.py [--json]
"""
from __future__ import annotations

import argparse
import json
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
SCENE = {"4": "病房", "5": "末班车"}


def row(t: str) -> dict:
    r = rates(t)
    ax = G.axes(t)
    return {"Bc": r["Bc"], "Dc": r["Dc"], "A": r["A"], "anad": rate_vf(t),
            "n13": sum(1 for k in G.ALL_AXES if BAND[k]["p10"] <= ax[k] <= BAND[k]["p90"]),
            "n": len(CJK.findall(t))}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    pairs = []
    for f in sorted((ROOT / "results" / "samples_bc17").glob("s*n14_*.md")):
        src = ROOT / "results" / "pool_200" / f.name
        if not src.exists():
            continue
        old = src.read_text(encoding="utf-8", errors="replace")
        new = f.read_text(encoding="utf-8", errors="replace")
        ro, rn = row(old), row(new)
        meta = json.loads((f.with_name(f.name + ".meta.json")).read_text(encoding="utf-8"))
        pairs.append({"file": f.name, "old": ro, "new": rn, "ratio": meta["ratio"],
                      "size": rn["n"] / max(ro["n"], 1)})

    print("配对 %d 份（N14 原文 → 修复稿）" % len(pairs))
    print("%-10s %4s %14s %14s %12s %s"
          % ("场景", "n", "Bc 前/后（中位）", "anad 前/后", "相似度 median", "汉字数比"))
    for sc in ("4", "5"):
        sub = [p for p in pairs if p["file"].startswith("s" + sc)]
        if not sub:
            continue
        b0 = sorted(p["old"]["Bc"] for p in sub)
        b1 = sorted(p["new"]["Bc"] for p in sub)
        a0 = sorted(p["old"]["anad"] for p in sub)
        a1 = sorted(p["new"]["anad"] for p in sub)
        rat = sorted(p["ratio"] for p in sub)
        siz = sorted(p["size"] for p in sub)
        print("%-10s %4d %6.2f → %6.2f  %6.2f → %6.2f  %8.3f  %s"
              % (SCENE[sc], len(sub), b0[len(b0) // 2], b1[len(b1) // 2],
                 a0[len(a0) // 2], a1[len(a1) // 2], rat[len(rat) // 2],
                 "%.2f–%.2f" % (siz[0], siz[-1])))

    down = sum(1 for p in pairs if p["new"]["Bc"] < p["old"]["Bc"] - 0.5)
    up = sum(1 for p in pairs if p["new"]["Bc"] > p["old"]["Bc"] + 0.5)
    flat = len(pairs) - down - up
    print("\nBc 变化：降 %d 份 / 升 %d 份 / 不变 %d 份（阈值 0.5/千字）" % (down, up, flat))

    print("顶针（anad）：达 ≤3.5‰ 份数 %d → %d；破 8‰ 份数 %d → %d"
          % (sum(1 for p in pairs if p["old"]["anad"] <= 3.5), sum(1 for p in pairs if p["new"]["anad"] <= 3.5),
             sum(1 for p in pairs if p["old"]["anad"] > 8), sum(1 for p in pairs if p["new"]["anad"] > 8)))
    print("全过 H 带：%d → %d 份" % (sum(1 for p in pairs if p["old"]["n13"] == 13),
                                   sum(1 for p in pairs if p["new"]["n13"] == 13)))
    print("在带数中位：%.0f → %.0f（13 轴）"
          % (sorted(p["old"]["n13"] for p in pairs)[len(pairs) // 2],
             sorted(p["new"]["n13"] for p in pairs)[len(pairs) // 2]))
    print("Dc max：%.2f → %.2f；A max：%.2f → %.2f"
          % (max(p["old"]["Dc"] for p in pairs), max(p["new"]["Dc"] for p in pairs),
             max(p["old"]["A"] for p in pairs), max(p["new"]["A"] for p in pairs)))

    if a.json:
        (ROOT / "results" / "bc17_compare.json").write_text(json.dumps(
            {"n": len(pairs), "down": down, "up": up, "flat": flat,
             "pairs": [{"file": p["file"], "bc_old": round(p["old"]["Bc"], 2),
                        "bc_new": round(p["new"]["Bc"], 2),
                        "ratio": p["ratio"], "size": round(p["size"], 3)} for p in pairs]},
            ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n→ results/bc17_compare.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
