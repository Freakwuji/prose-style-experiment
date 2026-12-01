#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R6b / R7 统计。

R6b：战斗场景独立重测。预注册 3 条（Bonferroni α=0.05/3=0.0167）：
  H-R6b1 句长 b > a（右尾）
  H-R6b2 ≤12 句 b < a（左尾）
  H-R6b3 句长方差 b < a（左尾）——这是"被推过头"的机制指标：R6 里 b 把 cv 压到 0.610

R7 ：分场景目标（f 臂）vs 复用 R6 的 a' 对照（非同批随机化，须注明）。预注册 3 条：
  H-R7a 对话 ≤12 句 f < a'（左尾）
  H-R7b 战斗 句长方差 f > a'（右尾）——分场景目标想修的就是这个
  H-R7c 战斗 ≤12 句 f < a'（左尾，且报告是否仍 ≥25%）
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from metrics import book_chapters, metrics as _m  # noqa: E402
from stats import cohens_d, mean, perm_tests, psd  # noqa: E402

R = ROOT / "results"
BASE = json.loads((R / "baseline.json").read_text(encoding="utf-8"))
SS = json.loads((R / "style_space.json").read_text(encoding="utf-8"))
AU = BASE["chapters"]
_rows = [_m(t) for _n, t in book_chapters()]
QA_MU, QA_SD = mean([r["quote_any_per1k"] for r in _rows]), psd([r["quote_any_per1k"] for r in _rows])
FX5 = ["mean_sent_len", "sent_len_cv", "share_le12", "share_gt35", "dash_per1k"]
BAND = SS["genre_band"]["band"]


def load(batch):
    return json.loads((R / f"results_{batch}.json").read_text(encoding="utf-8"))["samples"]


def vals(samples, arm, scene, metric):
    return [s["metrics"][metric] for s in samples if s["arm"] == arm and s["scene"] == scene]


def dist(mm):
    zs = [abs(mm[k] - AU["mu"][k]) / AU["sigma"][k] for k in FX5]
    zs.append(abs(mm["quote_any_per1k"] - QA_MU) / QA_SD)
    return sum(zs) / len(zs)


def cell(samples, arm, scene):
    g = [s for s in samples if s["arm"] == arm and s["scene"] == scene]
    if not g:
        return None
    mu = {k: round(mean([s["metrics"][k] for s in g]), 3) for k in FX5 + ["quote_any_per1k"]}
    return {"n": len(g), "metrics": mu, "mean_distance": round(mean([dist(s["metrics"]) for s in g]), 4),
            "outside_band": [k for k in FX5 if not (BAND[k][0] <= mu[k] <= BAND[k][1])],
            "chars_mean": round(mean([s["metrics"]["chars"] for s in g]), 1),
            "n_over_1200": sum(1 for s in g if s["metrics"]["chars"] > 1200)}


def contrast(samples, a_arm, b_arm, scene, metric, expect, label, alpha):
    va, vb = vals(samples, a_arm, scene, metric), vals(samples, b_arm, scene, metric)
    obs, p_left, p_right, p_two, min_one, sep = perm_tests(va, vb)
    p = p_right if expect == "b>a" else p_left
    return {"contrast": label, "scene": scene, "metric": metric, "arm_a": a_arm, "arm_b": b_arm,
            "mean_a": round(mean(va), 4), "mean_b": round(mean(vb), 4), "obs_b_minus_a": round(obs, 4),
            "d": round(cohens_d(va, vb), 3), "p_onesided": round(p, 4), "p_twosided": round(p_two, 4),
            "min_attainable_p": round(min_one, 6), "separated": bool(sep),
            "direction_ok": (obs > 0) if expect == "b>a" else (obs < 0),
            "passes_bonferroni": bool(p <= alpha), "alpha": alpha}


def run(name, samples, specs, alpha, out_name, extra=None):
    out = {"design": name, "alpha_bonferroni": alpha, "cells": {}, "contrasts": []}
    for arm in sorted({s["arm"] for s in samples}):
        for scene in sorted({s["scene"] for s in samples}):
            c = cell(samples, arm, scene)
            if c:
                out["cells"][f"{arm}/{scene}"] = c
                print(f"{arm}/{scene:9s} 距离 {c['mean_distance']:6.4f} 句长 {c['metrics']['mean_sent_len']:6.2f} "
                      f"cv {c['metrics']['sent_len_cv']:5.3f} ≤12 {c['metrics']['share_le12']:5.1f} "
                      f">35 {c['metrics']['share_gt35']:5.1f} 字数 {c['chars_mean']:6.1f} "
                      f"超1200 {c['n_over_1200']} 带外 {c['outside_band']}")
    print()
    for spec in specs:
        c = contrast(samples, *spec, alpha)
        out["contrasts"].append(c)
        print(f"  {c['contrast']:26s} {c['metric']:14s} {c['mean_a']:7.3f} → {c['mean_b']:7.3f}  "
              f"d {c['d']:+6.3f}  p1 {c['p_onesided']:.4f}  "
              f"{'过' if c['passes_bonferroni'] else '未过'} α={alpha}"
              f"{'  完全分离' if c['separated'] else ''}{'' if c['direction_ok'] else '  方向相反'}")
    out["n_pass_bonferroni"] = sum(1 for c in out["contrasts"] if c["passes_bonferroni"])
    if extra:
        out.update(extra)
    (R / out_name).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n过 Bonferroni {out['n_pass_bonferroni']}/{len(out['contrasts'])}；写入 {out_name}")


def main():
    which = sys.argv[1:] or ["r6b", "r7"]
    if "r6b" in which:
        s = load("r6b")
        print("=== R6b 战斗场景独立重测（12 份）===")
        run("R6b：战斗场景独立重测 a' vs b'，各 6 次", s,
            [("a", "b", "combat", "mean_sent_len", "b>a", "H-R6b1 句长"),
             ("a", "b", "combat", "share_le12", "b<a", "H-R6b2 ≤12 句"),
             ("a", "b", "combat", "sent_len_cv", "b<a", "H-R6b3 句长方差")],
            0.0167, "stats_r6b.json",
            {"note": "H-R6b3 是机制指标：R6 的 b 臂把 cv 压到 0.610（体裁带下缘 0.702）"})
    if "r7" in which:
        f = load("r7")
        a6 = [s for s in load("r6") if s["arm"] == "a"]
        both = f + a6
        print("\n=== R7 分场景目标（f 臂 12 份 vs R6 的 a' 12 份，控制复用）===")
        run("R7：分场景数值目标 f vs R6 的 a'", both,
            [("a", "f", "dialogue", "share_le12", "b<a", "H-R7a 对话 ≤12 句"),
             ("a", "f", "combat", "sent_len_cv", "b>a", "H-R7b 战斗 句长方差"),
             ("a", "f", "combat", "share_le12", "b<a", "H-R7c 战斗 ≤12 句")],
            0.0167, "stats_r7.json",
            {"note": "对照 a' 复用 R6（同提示词），非同批随机化；对比须注明这一点"})


if __name__ == "__main__":
    main()
