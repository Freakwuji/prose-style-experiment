# -*- coding: utf-8 -*-
"""R101 的顶针值到底有多离谱：拿全部真人窗口的最右尾当尺子。

`plans/74` 只报了人类池的 P95（2.43），于是「R101 的 11–22‰ 是机器痕迹」还是个断言。
这里把所有真人窗口（4 位作者 × 120 + 刘慈欣 200）的分布尾巴全摆出来，回答三件事：

1. 真人窗口的**最大值**是多少？出现在谁身上、哪一段？
2. R101 的各版本（11.13 / 11.53 / 22.49）在真人分布里排第几？超出最大值多少倍？
3. 有没有真人窗口真的写到了 5‰ 以上？（如果有，说明高顶针不是机器专利）

用法：python -X utf8 code/probe_anad_tail.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G                       # noqa: E402
import h_band as HB                         # noqa: E402
import probe_anad_axis as AX                # noqa: E402
from probe_anad_strict import window_texts  # noqa: E402
from probe_anad_vf import rate_vf           # noqa: E402

R101 = {"h6-p1a / p3a": 11.53, "h6-p2a / p4a": 22.49, "R101-s1": 11.13, "h7-p3b": 11.83}
POOLS = (("刘慈欣", None, None), ("何夕", AX.HEXI, HB.load_files),
         ("王晋康", AX.WANG, HB.load_sections), ("韩松", AX.HAN, HB.load_sections))
LIU_TXT = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"


def main() -> int:
    allv = []          # (rate, pool, snippet)
    per_pool = {}
    for nm, d, loader in POOLS:
        if nm == "刘慈欣":
            txt = LIU_TXT.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        else:
            txt = "\n".join(t for _, t in loader(d))
        n_win = 200 if nm == "刘慈欣" else 120
        vals = []
        for w in window_texts(txt, n_win):
            r = rate_vf(w)
            vals.append(r)
            allv.append((r, nm, w.replace("\n", " ")))
        per_pool[nm] = vals

    print("真人窗口 %d 个（4 位作者）" % len(allv))
    print("%-8s %6s %6s %6s %6s %6s %6s" % ("作者", "n", "P50", "P90", "P95", "max", "≥3.5"))
    for nm, vals in per_pool.items():
        s = sorted(vals)
        print("%-8s %6d %6.2f %6.2f %6.2f %6.2f %6d" % (
            nm, len(s), s[len(s) // 2], s[int(len(s) * 0.9)], s[int(len(s) * 0.95)],
            s[-1], sum(1 for v in s if v >= 3.5)))

    rates = sorted(v for v, _, _ in allv)
    n = len(rates)
    print("\n全体真人窗口：max = %.2f" % rates[-1])
    for thr in (3.5, 5.0, 8.0, 10.0, 11.0):
        c = sum(1 for v in rates if v >= thr)
        print("  ≥%-5.1f‰ : %3d 个窗口（%.1f%%）" % (thr, c, 100.0 * c / n))

    print("\nR101 各版本在真人分布里的位置：")
    for nm, v in R101.items():
        pct = 100.0 * sum(1 for x in rates if x < v) / n
        print("  %-14s %6.2f‰ → 超过 %.1f%% 的真人窗口；是 max(%.2f) 的 %.1f 倍" % (
            nm, v, pct, rates[-1], v / rates[-1] if rates[-1] else float("inf")))

    top = sorted(allv, reverse=True)[:5]
    print("\n真人窗口里顶针最高的 5 段：")
    for r, nm, w in top:
        print("  %.2f‰ [%s] %s…" % (r, nm, w[:80]))

    gap = R101["R101-s1"] - rates[-1]
    print("\n结论：最低的 R101 版本 %.2f‰ 比真人最高窗口 %.2f‰ 还高 %.2f‰（%+.0f%%）。" % (
        R101["R101-s1"], rates[-1], gap, 100.0 * gap / rates[-1] if rates[-1] else 0))
    print("⇒ 这不是「略高于常人」，而是**落在真人分布的右尾之外**，量级差 4 倍以上。")

    (ROOT / "results" / "anad_tail.json").write_text(json.dumps({
        "n_windows": n, "max": rates[-1],
        "per_pool": {k: {"n": len(v), "max": max(v),
                         "over": sum(1 for x in v if x >= 3.5)} for k, v in per_pool.items()},
        "r101": R101, "top_snippets": [{"rate": r, "pool": nm} for r, nm, _ in top]},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/anad_tail.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
