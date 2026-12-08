# -*- coding: utf-8 -*-
"""`plans/534`：**同一批源稿 × 多个模型的同一条守卫**——三模型对照表 + 配对检验。

  python -X utf8 code/qa_model_swap.py --src a_q4_s3_cg24 --scene 3 --pat s3c \
      --arms a_c3list_q4_s3:a_deepseek,a_qwf_c3list_q4_s3:a_qwen,a_glm_c3list_q4_s3:a_glm

要点：**只在四个臂都存在的文件名上配对**（源 + 各 dst），所以 n 完全一致、转移表可比。
`O3c` 的伤害（`A109`/`A110` 的"整篇重写 −8~−10 点"）在换模型时会以"内带率"直接显形。
"""
from __future__ import annotations

import argparse
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import band_twoside as BS      # noqa: E402

POOL = ROOT / "results" / "pool_n19"
LO, HI = 39.13, 78.26


def flags(t: str) -> dict:
    x = BS.feat(t)
    g = 600 <= x["len"] <= 900
    c = x["C3"] == 0
    b = LO <= x["O3c"] <= HI
    return {"len": x["len"], "O3c": x["O3c"], "C3": x["C3"],
            "gate": g, "c3": c, "band": b,
            "clean": g and c, "strict": g and c and b}


def rates(rows: list[dict]) -> dict:
    n = len(rows)
    f = lambda k: 100.0 * sum(1 for r in rows if r[k]) / n      # noqa: E731
    return {"n": n, "中位": st.median([r["len"] for r in rows]),
            "C3%": 100.0 * sum(1 for r in rows if r["C3"] > 0) / n,
            "干净稿": f("clean"), "严格率": f("strict"), "内带": f("band"),
            "O3c均值": st.mean([r["O3c"] for r in rows])}


def binom_two_sided(b: int, c: int) -> float:
    if b + c == 0:
        return 1.0
    k = min(b, c)
    n = b + c
    tot = sum(_comb(n, i) for i in range(n + 1))
    return min(1.0, 2.0 * sum(_comb(n, i) for i in range(k + 1)) / tot)


def _comb(n: int, k: int) -> int:
    from math import comb
    return comb(n, k)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="a_q4_s3_cg24")
    ap.add_argument("--scene", default="3")
    ap.add_argument("--pat", default="s3c")
    ap.add_argument("--arms", default="")
    a = ap.parse_args()

    arms = [x.split(":") for x in a.arms.split(",") if x]
    src_dir = POOL / a.src
    names = sorted(p.name for p in src_dir.glob("%s*.md" % a.pat))
    keep = []
    for nm in names:
        if (src_dir / nm).exists() and all((POOL / t / nm).exists() for t, _ in arms):
            keep.append(nm)
    print("四臂共有文件 %d 篇（源 %s）" % (len(keep), a.src))
    if not keep:
        return 1

    src = [flags((src_dir / nm).read_text(encoding="utf-8-sig")) for nm in keep]
    table = [("源", rates(src))]
    details = {}
    for tag, label in arms:
        rows = [flags((POOL / tag / nm).read_text(encoding="utf-8-sig")) for nm in keep]
        details[label] = rows
        table.append((label, rates(rows)))

    hdr = "%-12s %4s %7s %7s %7s %7s %7s %8s"
    print()
    print(hdr % ("臂", "n", "中位", "C3%", "干净稿", "严格率", "内带%", "O3c均值"))
    for label, r in table:
        print(hdr % (label, r["n"], "%.1f" % r["中位"], "%.1f" % r["C3%"],
                     "%.1f" % r["干净稿"], "%.1f" % r["严格率"], "%.1f" % r["内带"],
                     "%.1f" % r["O3c均值"]))

    print()
    print("== 配对（每个模型 vs 源，n=%d）==" % len(keep))
    base_rate = table[0][1]["严格率"]
    for label, rows in details.items():
        b = sum(1 for s, d in zip(src, rows) if (not s["strict"]) and d["strict"])
        c = sum(1 for s, d in zip(src, rows) if s["strict"] and (not d["strict"]))
        held = sum(1 for s, d in zip(src, rows) if s["strict"] and d["strict"])
        p = binom_two_sided(b, c)
        dO = [d["O3c"] - s["O3c"] for s, d in zip(src, rows)]
        dl = [d["len"] - s["len"] for s, d in zip(src, rows)]
        rate = [r for lb, r in table if lb == label][0]["严格率"]
        print("%-10s b=%2d c=%2d 守住=%2d  严格率 %5.1f→%5.1f (%+.1fpp)  p=%.4f"
              % (label, b, c, held, base_rate, rate, rate - base_rate, p))
        print("           ΔO3c 均值 %+6.2f 中位 %+6.2f ｜ Δlen 均值 %+7.1f ｜ 上升 %d/%d"
              % (st.mean(dO), st.median(dO), st.mean(dl),
                 sum(1 for x in dO if x > 0), len(dO)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
