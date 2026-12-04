# -*- coding: utf-8 -*-
"""R333 统计自我更正：重新核算批级噪声模型与配对检验。

起因：自 plans/186 起，所有"X 倍噪声"都用 A5 同文改写噪声（4.8 字）做分母，
但跨批比较该用的是**跨篇抽样 SD**（本轮实测 ≈19 字）。两者回答的不是同一个问题。

本脚本只做三件事，且只读已有数据、不生成：
  1. 列出 9 批 36 篇的批内 SD / SE，给出跨批比较该用的噪声量级；
  2. 按 2×2（段长 × 回访表）与配额开/关做配对检验（配对 = 同场景 + 同实体表）；
  3. 做符号检验与功效估算，说明 n=4 能检出多大效应。

用法：
  python -X utf8 code/noise_recheck.py
  python -X utf8 code/noise_recheck.py --json
"""
from __future__ import annotations

import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from b4_char import b4_char   # noqa: E402

R = ROOT / "results"
A5_NOISE = 4.8        # plans/183：同文中性改写的噪声
CELLS = {
    "b2": "gen_v6/b2", "b3": "gen_v6/b3", "c2": "gen_v6/c2",
    "c2d": "gen_v7/c2d", "c5": "gen_v7/c5",
    "pA": "gen_v8/pathA", "pB": "gen_v8/pathB",
    "rvshort": "gen_v8/rvshort", "rvlong": "gen_v8/rvlong",
}
T_CRIT_3 = 3.18       # t(.05, df=3) 双侧


def vals(d: str) -> list[float]:
    return [b4_char(f.read_text(encoding="utf-8"))["mean_gap_char"]
            for f in sorted((R / d).glob("s*.md"))]


def paired(a: list[float], b: list[float]) -> dict:
    diffs = [y - x for x, y in zip(a, b)]
    m, sd = st.mean(diffs), st.stdev(diffs)
    se = sd / math.sqrt(len(diffs))
    k = sum(1 for d in diffs if d > 0)
    n = len(diffs)
    p = sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n if k > n / 2 else \
        sum(math.comb(n, i) for i in range(0, k + 1)) / 2 ** n
    return {"diffs": diffs, "mean": m, "sd": sd, "se": se, "t": m / se,
            "k_positive": k, "n": n, "sign_p": p,
            "significant": abs(m / se) > T_CRIT_3}


def main() -> int:
    v = {k: vals(d) for k, d in CELLS.items()}

    print("\n   批内离散（跨批比较的噪声来源）")
    print("   %-9s %3s %8s %7s %7s %7s"
          % ("批", "n", "均值", "SD", "SE", "极差"))
    sds = []
    for k in CELLS:
        x = v[k]
        sds.append(st.stdev(x))
        print("   %-9s %3d %8.1f %7.1f %7.1f %7.1f"
              % (k, len(x), st.mean(x), st.stdev(x),
                 st.stdev(x) / math.sqrt(len(x)), max(x) - min(x)))
    pooled = st.mean(sds)
    print("\n   合并批内 SD = %.1f 字   ← 跨篇抽样噪声（跨批比较用它）" % pooled)
    print("   A5 同文改写噪声 = %.1f 字   ← 只说明'这一篇重写变多少'" % A5_NOISE)
    print("   批均值 SE(n=4) ≈ %.1f 字 ⇒ 两批均值差 < %.0f 字不可判"
          % (pooled / 2, pooled))

    print("\n   配对检验（配额 关→开；配对 = 同场景 + 同实体表）")
    tests = [("短段", "rvshort", "pA"), ("长段", "c2d", "rvlong")]
    res = {}
    all_diffs = []
    for tag, a, b in tests:
        r = paired(v[a], v[b])
        res[tag] = r
        all_diffs += r["diffs"]
        print("     %s  %s(%s) → %s(%s)" % (tag, "无配额", a, "有配额", b))
        print("      配对差 %s" % [round(x, 1) for x in r["diffs"]])
        print("      均值 %+.1f  SD %.1f  SE %.1f  t=%+.2f  ⇒ %s"
              % (r["mean"], r["sd"], r["se"], r["t"],
                 "显著" if r["significant"] else "不显著(t.05,df=3=3.18)"))
    k = sum(1 for d in all_diffs if d > 0)
    n = len(all_diffs)
    p = sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n
    print("     \n     合并八个配对：同向为正 %d/%d，符号检验单侧 p=%.4f"
          % (k, n, p))

    print("\n   2×2 组均值（段长 × 回访表，均为无配额）")
    grid = {
        "长段+回访": ["c2", "c2d"], "长段+无回访": ["b2", "b3"],
        "短段+回访": ["rvshort"], "短段+无回访": ["c5"],
    }
    gm = {}
    for g, keys in grid.items():
        x = [i for k2 in keys for i in v[k2]]
        gm[g] = (st.mean(x), st.stdev(x) / math.sqrt(len(x)), len(x))
        print("     %-14s n=%2d  均值 %6.1f  SE %5.1f" % (g, len(x), gm[g][0], gm[g][1]))
    for fmt in ("长段", "短段"):
        (m1, e1, n1), (m2, e2, n2) = gm[fmt + "+无回访"], gm[fmt + "+回访"]
        d, se = m2 - m1, math.sqrt(e1 ** 2 + e2 ** 2)
        print("     %s 回访表效应 %+.1f  SE %.1f  t=%+.2f"
              % (fmt, d, se, d / se))

    print("\n   功效（α=.05 双侧，80%）")
    for eff, sd in ((25, pooled), (30, pooled), (36, pooled), (25, 28)):
        need = math.ceil(2 * (2.8 * sd / eff) ** 2)
        print("     效应 %d 字、SD %.0f → 每组需 n=%d" % (eff, sd, need))

    if "--json" in sys.argv:
        out = {"pooled_sd": pooled, "a5_noise": A5_NOISE,
               "batch_sd": {k: st.stdev(v[k]) for k in CELLS},
               "paired": res, "sign_test": {"k": k, "n": n, "p_one_sided": p},
               "grid": gm}
        p2 = R / "noise_recheck.json"
        p2.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                      encoding="utf-8", newline="")
        print("\n→ %s" % p2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
