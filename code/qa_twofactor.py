# -*- coding: utf-8 -*-
"""`plans/916`：**材料 × 题面 两因素表**。0 calls。

读 `results/qa_run912_*.json`（`qa_run912.py --score-only` 的产物，字段 sw/cliche_v8/diff_pct…），
按格汇总，报：套话均值与 SD、∧ 与 Wilson CI、差异占比、删词量；
再做（若格数够）材料主效应 / 题面主效应 / 交互的粗分解与 MDE。

用法：
  python -X utf8 code/qa_twofactor.py --cells p1m1=a_mat2_p1 p1m2=a_run912_a_m2_p1m2 ...
  （省略 --cells 时按约定 tag 名自动找）
"""
import argparse
import glob
import itertools
import json
import os
import statistics as st
import sys

ROOT = os.getcwd()
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
CELLS = ["p1m1", "p1m2", "p1m3", "p2m1", "p2m2", "p2m3", "p3m1", "p3m2", "p3m3"]
DEFAULT_MAP = {
    "p1m1": "a_m2p1m1_base", "p1m2": "a_m2_p1m2", "p1m3": "a_m2_p1m3",
    "p2m1": "a_mat2_p2_s", "p2m2": "a_m2_p2m2_s", "p2m3": "a_m2_p2m3_s",
    "p3m1": "a_m2p3m1_s", "p3m2": "a_m2_p3m2_s", "p3m3": "a_m2_p3m3_s",
}


def load_tag(tag):
    for p in ("results/qa_run912_%s.json" % tag, "results/qa_run912_%s.json" % tag.replace("a_", "")):
        if os.path.exists(p):
            return json.load(open(p, encoding="utf-8"))
    return None


ap = argparse.ArgumentParser()
ap.add_argument("--cells", nargs="*", default=[])
ap.add_argument("--auto", action="store_true")
a = ap.parse_args()

mapping = {}
for spec in a.cells:
    k, v = spec.split("=", 1)
    mapping[k] = v
if a.auto or not mapping:
    mapping = dict(DEFAULT_MAP)
    for f in glob.glob("results/qa_run912_*.json"):
        base = os.path.basename(f)[len("qa_run912_"):-len(".json")]
        for c in CELLS:
            if c in base and c not in mapping:
                mapping[c] = base

rows = {}
for c in CELLS:
    if c not in mapping:
        continue
    d = load_tag(mapping[c])
    if not d:
        print("（缺格 %s：找不到 %s 的读数）" % (c, mapping[c]))
        continue
    cl = [r["c8"] for r in d["rows"]]
    rows[c] = dict(tag=mapping[c], n=d["n"], cliche=d["cliche_v8"], sd=round(st.stdev(cl), 3) if len(cl) > 1 else 0,
                   sw=d["sw"], ci=d["sw_ci"], cjk=d["cjk"], diff_pct=d["diff_pct"],
                   del_per=d["del_per_piece"], human_ratio=d["human_ratio"])

print("=" * 84)
print("材料 × 题面 两因素表（v8 管道；读数来自 qa_run912 --score-only）")
print("=" * 84)
print("%-6s %-22s %4s %8s %7s %7s %14s %7s %7s" %
      ("格", "tag", "n", "套话", "SD", "人类×", "∧（Wilson 95%）", "汉字", "差异%"))
for c in CELLS:
    if c in rows:
        r = rows[c]
        print("%-6s %-22s %4d %8.3f %7.3f %7.2f %6.1f [%4.1f,%5.1f] %7.1f %7.2f" %
              (c, r["tag"][:22], r["n"], r["cliche"], r["sd"], r["human_ratio"],
               r["sw"], r["ci"][0], r["ci"][1], r["cjk"], r["diff_pct"]))
    else:
        print("%-6s %-22s   —（未跑）" % (c, ""))

print()
print("MDE 参考（密度量，α=0.05 双侧近似 2.8·SD·√(2/n)）：")
for c in CELLS:
    if c in rows and rows[c]["n"]:
        sd = rows[c]["sd"] or 0.5
        print("  %s  n=%d  SD=%.3f  MDE_density=%.3f（= %.1f%% of 人类 3.0113）" %
              (c, rows[c]["n"], sd, 2.8 * sd * (2.0 / rows[c]["n"]) ** 0.5,
               100 * 2.8 * sd * (2.0 / rows[c]["n"]) ** 0.5 / 3.0113))

full = [c for c in CELLS if c in rows]
cells_full = len(full) == 9
print()
if not cells_full:
    print("两因素分解：**未做**（当前只有 %d/9 格）" % len(full))
    sys.exit(0)

# 粗分解：材料主效应（同题面内三素材的极差）、题面主效应（同素材内三题面的极差）、交互残差
metric = "cliche"
print("两因素粗分解（度量：%s）" % metric)
mat_eff, prem_eff = [], []
for p in ("p1", "p2", "p3"):
    vals = [rows["%sm%d" % (p, m)][metric] for m in (1, 2, 3)]
    mat_eff.append(max(vals) - min(vals))
    print("  题面 %s：三素材 %s ⇒ 材料极差 %.3f" % (p, ["%.3f" % v for v in vals], mat_eff[-1]))
for m in (1, 2, 3):
    vals = [rows["p%dm%d" % (p, m)][metric] for p in (1, 2, 3)]
    prem_eff.append(max(vals) - min(vals))
    print("  素材 m%d：三题面 %s ⇒ 题面极差 %.3f" % (m, ["%.3f" % v for v in vals], prem_eff[-1]))
grand = st.mean(rows[c][metric] for c in full)
resid = []
for p in (1, 2, 3):
    for m in (1, 2, 3):
        cell = rows["p%dm%d" % (p, m)][metric]
        pm = st.mean(rows["p%dm%d" % (p, mm)][metric] for mm in (1, 2, 3))
        mm_ = st.mean(rows["p%d%sm%d" % (pp, "", m)][metric] for pp in (1, 2, 3))
        resid.append(cell - pm - mm_ + grand)
print("  平均材料极差 %.3f / 平均题面极差 %.3f / 交互残差 RMS %.3f" %
      (st.mean(mat_eff), st.mean(prem_eff), (sum(r * r for r in resid) / len(resid)) ** 0.5))
