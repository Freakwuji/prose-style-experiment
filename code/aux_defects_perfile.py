# -*- coding: utf-8 -*-
"""辅助侧 · 逐文件分布：R101 在「缺陷合成」上到底是离群还是仅略高？各项的分离能力如何？

只用 aux_defects_wide.json 的组均值不够——组均值会把臂内的干净样本和脏样本混在一起。
这里逐文件算，给出：
  1) 全部真人+臂文件（排除 R101）的合成分布，R101 的分位；
  2) 每项缺陷单独做「阈值判别」：以真人最大值/臂 99 分位为界，看谁越界；
  3) 结论性判断：哪一项真正有区分力，哪一项没有（甚至反向）。
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from aux_defects import corpus_windows, detect  # noqa: E402

KEYS = ("A", "Bs", "Bc", "C", "Ds", "Dc")
REAL = [ROOT / "evals/blind/r6/src" / f"s{i}.txt" for i in (1, 2, 3, 4)] + \
       [ROOT / "results/eval_texts_h6" / f"human_s{i}.md" for i in (1, 2)]
R101 = [ROOT / "results/eval_texts_h6" / f"r101_s{i}.md" for i in (1, 2)] + \
       [ROOT / "results/samples_r97" / f"s{i}n12.md" for i in (1, 2)]
N4 = [ROOT / "results/eval_texts_h6" / f"n4_s{i}.md" for i in (1, 2)]
ARMS = []
for pat, sub in (("*base*.md", "samples_r109"), ("*quota*.md", "samples_r109"),
                 ("ds_len_*.md", "samples_r147"), ("*.md", "samples_r145"),
                 ("s*d.md", "samples_r28")):
    ARMS += sorted((ROOT / "results" / sub).glob(pat))
ARMS += [p for p in sorted((ROOT / "results/samples_r44").glob("s*r44.md")) if p.stem != "s4r44"]


def rate(p: Path) -> dict:
    return detect(p.read_text(encoding="utf-8", errors="replace"))["rate"]


def comp(r: dict) -> float:
    return r["A"] + r["Bc"] + r["Dc"]


def main() -> None:
    real = {p.name: rate(p) for p in REAL}
    r101 = {p.name: rate(p) for p in R101}
    n4 = {p.name: rate(p) for p in N4}
    arms = {p.name: rate(p) for p in ARMS if p.exists()}

    pool = {**real, **n4, **arms}          # 非 R101 总体
    cs = sorted(comp(v) for v in pool.values())
    print(f"非 R101 总体 n={len(cs)}，合成(A+Bc+Dc) 中位数={st.median(cs):.2f} "
          f"最大={max(cs):.2f} 最小={min(cs):.2f}")
    print("R101 各文件合成：")
    for k, v in r101.items():
        c = comp(v)
        pct = sum(1 for x in cs if x <= c) / len(cs)
        print(f"  {k:14s} {c:7.2f}  → 高于非R101总体 {pct:.0%} 的样本"
              f"（最大非R101={max(cs):.2f}，倍数={c / max(cs):.1f}×）")

    print("\n单项分离力（真人 max / 臂 99 分位 / R101 min）：")
    for k in KEYS:
        rv = [v[k] for v in real.values()]
        av = [v[k] for v in arms.values()]
        gv = [v[k] for v in r101.values()]
        nv = [v[k] for v in n4.values()]
        arm_max = max(av) if av else 0
        ok = min(gv) > max(max(rv), arm_max)
        print(f"  {k:2s} 真人max={max(rv):5.2f} 臂max={arm_max:5.2f} N4max={max(nv):5.2f} "
              f"R101min={min(gv):5.2f}  {'✅ 完全分离' if ok else '✗ 与臂重叠'}")

    print("\n逐文件 Dc（小句顶针）全清单：")
    for name, v in sorted({**real, **n4, **arms, **r101}.items(), key=lambda x: -x[1]["Dc"]):
        tag = "R101" if name in r101 else ("N4" if name in n4 else ("真人" if name in real else "臂"))
        print(f"  {tag:4s} {name:26s} Dc={v['Dc']:5.2f} A={v['A']:4.2f} Bc={v['Bc']:5.2f}")

    out = {"pool_n": len(cs), "pool_median_composite": st.median(cs),
           "pool_max_composite": max(cs),
           "r101": {k: {"rate": v, "composite": comp(v)} for k, v in r101.items()},
           "real": real, "n4": n4}
    (ROOT / "results" / "aux_defects_perfile.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/aux_defects_perfile.json")


if __name__ == "__main__":
    main()
