#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R6 统计：n=6 复现 N2 的 b 臂结论。

预注册（4 条，Bonferroni α=0.05/4=0.0125）：
  H-R6a  对话：b' 均句长 > a'        右尾
  H-R6b  对话：b' ≤12 字句 < a'      左尾
  H-R6c  战斗：b' 均句长 > a'        右尾
  H-R6d  战斗：b' ≤12 字句 < a'      左尾
n=6 时穷举 6v6=924 种二分，单侧最小 p = 0.00108，α=0.0125 可达，所以这一批第一次能真正谈"显著"。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from metrics import book_chapters, metrics as _m  # noqa: E402
from stats import cohens_d, mean, perm_tests, psd  # noqa: E402

R = ROOT / "results"
RES = json.loads((R / "results_r6.json").read_text(encoding="utf-8"))
BASE = json.loads((R / "baseline.json").read_text(encoding="utf-8"))
SS = json.loads((R / "style_space.json").read_text(encoding="utf-8"))
AU = BASE["chapters"]
_rows = [_m(t) for _n, t in book_chapters()]
QA_MU, QA_SD = mean([r["quote_any_per1k"] for r in _rows]), psd([r["quote_any_per1k"] for r in _rows])
FX5 = ["mean_sent_len", "sent_len_cv", "share_le12", "share_gt35", "dash_per1k"]
ALPHA = 0.0125


def vals(arm, scene, metric):
    return [s["metrics"][metric] for s in RES["samples"]
            if s["arm"] == arm and s["scene"] == scene]


def dist(arm, scene):
    out = []
    for s in RES["samples"]:
        if s["arm"] != arm or s["scene"] != scene:
            continue
        m = s["metrics"]
        zs = [abs(m[k] - AU["mu"][k]) / AU["sigma"][k] for k in FX5]
        zs.append(abs(m["quote_any_per1k"] - QA_MU) / QA_SD)
        out.append(sum(zs) / len(zs))
    return out


def contrast(name, arm_a, arm_b, scene, metric, expect, prereg=True):
    va, vb = vals(arm_a, scene, metric), vals(arm_b, scene, metric)
    obs, p_left, p_right, p_two, min_one, sep = perm_tests(va, vb)
    p = p_right if expect == "b>a" else p_left
    return {"contrast": name, "scene": scene, "metric": metric, "prereg": prereg,
            "mean_a": round(mean(va), 4), "mean_b": round(mean(vb), 4),
            "obs_b_minus_a": round(obs, 4), "d": round(cohens_d(va, vb), 3),
            "p_onesided": round(p, 4), "p_twosided": round(p_two, 4),
            "min_attainable_p": round(min_one, 6), "separated": bool(sep),
            "direction_ok": (obs > 0) if expect == "b>a" else (obs < 0),
            "passes_bonferroni": bool(p <= ALPHA)}


def main():
    band = SS["genre_band"]["band"]
    out = {"design": RES["design"],
           "prereg": "H-R6a/b 对话句长与 ≤12；H-R6c/d 战斗句长与 ≤12；Bonferroni α=0.0125",
           "n_per_cell": 6, "cells": {}}
    for scene in ("dialogue", "combat"):
        for arm in ("a", "b"):
            gm = {k: round(mean(vals(arm, scene, k)), 3) for k in FX5 + ["quote_any_per1k"]}
            outside = [k for k in FX5 if not (band[k][0] <= gm[k] <= band[k][1])]
            ch = vals(arm, scene, "chars")
            out["cells"][f"{arm}/{scene}"] = {
                "mean_distance": round(mean(dist(arm, scene)), 4), "metrics": gm,
                "outside_band": outside, "n": len(ch),
                "chars_mean": round(mean(ch), 1), "n_over_1200": sum(1 for c in ch if c > 1200)}
            c = out["cells"][f"{arm}/{scene}"]
            print(f"{arm}/{scene:9s} 距离 {c['mean_distance']:6.4f} 句长 {gm['mean_sent_len']:6.2f} "
                  f"≤12 {gm['share_le12']:5.1f} >35 {gm['share_gt35']:5.1f} 引号 {gm['quote_any_per1k']:6.2f} "
                  f"字数 {c['chars_mean']:6.1f} 超1200 {c['n_over_1200']} 带外 {outside}")

    out["contrasts"] = [
        contrast("H-R6a 句长（对话）", "a", "b", "dialogue", "mean_sent_len", "b>a"),
        contrast("H-R6b ≤12（对话）", "a", "b", "dialogue", "share_le12", "b<a"),
        contrast("H-R6c 句长（战斗）", "a", "b", "combat", "mean_sent_len", "b>a"),
        contrast("H-R6d ≤12（战斗）", "a", "b", "combat", "share_le12", "b<a"),
    ]
    print("\n预注册对比（α=0.0125）：")
    for c in out["contrasts"]:
        print(f"  {c['contrast']:20s} {c['metric']:14s} {c['mean_a']:7.3f} → {c['mean_b']:7.3f}  "
              f"d {c['d']:+6.3f}  p1 {c['p_onesided']:.4f} p2 {c['p_twosided']:.4f}  "
              f"{'过 Bonferroni' if c['passes_bonferroni'] else '未过 Bonferroni'}"
              f"{'  完全分离' if c['separated'] else ''}{'' if c['direction_ok'] else '  方向相反'}")

    out["n_pass_bonferroni"] = sum(1 for c in out["contrasts"] if c["passes_bonferroni"])
    out["n_separated"] = sum(1 for c in out["contrasts"] if c["separated"])
    (R / "stats_r6.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n过 Bonferroni {out['n_pass_bonferroni']}/4；完全分离 {out['n_separated']}/4")
    print("写入", R / "stats_r6.json")


if __name__ == "__main__":
    main()
