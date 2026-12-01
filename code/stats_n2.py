#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""N2 统计：a 基线 / b 定量目标 / c 体裁内示范。

预注册：
  H-N2a  b 的均句长 > a         → perm_tests(a=a, b=b) 右尾
  H-N2b  c 的 ≤12 字句占比 < a   → perm_tests(a=a, b=c) 左尾
探索性：两臂的距离变化、是否进体裁带、引号口径的写法差异。
n=3/格，单侧最小 p=0.10，只报方向与效应量。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from metrics import book_chapters, metrics as _m  # noqa: E402
from stats import cohens_d, mean, perm_tests, psd  # noqa: E402

R = ROOT / "results"
RES = json.loads((R / "results_n2.json").read_text(encoding="utf-8"))
BASE = json.loads((R / "baseline.json").read_text(encoding="utf-8"))
SS = json.loads((R / "style_space.json").read_text(encoding="utf-8"))
AU = BASE["chapters"]
_rows = [_m(t) for _n, t in book_chapters()]
QA_MU = mean([r["quote_any_per1k"] for r in _rows])
QA_SD = psd([r["quote_any_per1k"] for r in _rows])
FX5 = ["mean_sent_len", "sent_len_cv", "share_le12", "share_gt35", "dash_per1k"]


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


def contrast(name, arm_a, arm_b, scene, metric, expect):
    va, vb = vals(arm_a, scene, metric), vals(arm_b, scene, metric)
    obs, p_left, p_right, p_two, min_one, sep = perm_tests(va, vb)
    p = p_right if expect == "b>a" else p_left
    return {"contrast": name, "scene": scene, "metric": metric,
            "mean_a": round(mean(va), 4), "mean_b": round(mean(vb), 4),
            "obs_b_minus_a": round(obs, 4), "d": round(cohens_d(va, vb), 3),
            "p_onesided": round(p, 4), "p_twosided": round(p_two, 4),
            "min_attainable_p": round(min_one, 4), "separated": bool(sep),
            "direction_ok": (obs > 0) if expect == "b>a" else (obs < 0)}


def main():
    band = SS["genre_band"]["band"]
    out = {"design": RES["design"],
           "prereg": {"H-N2a": "b 均句长 > a", "H-N2b": "c 的 ≤12 字句占比 < a"},
           "note": "n=3/格；穷举二分单侧最小 p=0.10；不称显著",
           "author_quote_any": {"mu": round(QA_MU, 4), "sd": round(QA_SD, 4)},
           "cells": {}}
    for scene in ("dialogue", "combat"):
        for arm in ("a", "b", "c"):
            d = dist(arm, scene)
            gm = {}
            for k in FX5 + ["quote_any_per1k"]:
                gm[k] = round(mean(vals(arm, scene, k)), 3)
            outside = [k for k in FX5 if not (band[k][0] <= gm[k] <= band[k][1])]
            out["cells"][f"{arm}/{scene}"] = {"mean_distance": round(mean(d), 4),
                                              "metrics": gm, "outside_band": outside,
                                              "n": len(d)}
            print(f"{arm}/{scene:9s} 距离 {out['cells'][f'{arm}/{scene}']['mean_distance']:6.4f}  "
                  f"句长 {gm['mean_sent_len']:6.2f} ≤12 {gm['share_le12']:5.1f} "
                  f">35 {gm['share_gt35']:5.1f} 引号 {gm['quote_any_per1k']:6.2f} 带外 {outside}")

    out["contrasts"] = []
    for scene in ("dialogue", "combat"):
        out["contrasts"] += [
            contrast(f"H-N2a b vs a（{scene}）", "a", "b", scene, "mean_sent_len", "b>a"),
            contrast(f"H-N2b c vs a（{scene}）", "a", "c", scene, "share_le12", "b<a"),
            contrast(f"exp b 的 ≤12（{scene}）", "a", "b", scene, "share_le12", "b<a"),
            contrast(f"exp c 的句长（{scene}）", "a", "c", scene, "mean_sent_len", "b>a"),
        ]
    print("\n对比:")
    for c in out["contrasts"]:
        tag = "方向符合" if c["direction_ok"] else "方向相反"
        print(f"  {c['contrast']:26s} {c['metric']:14s} {c['mean_a']:7.3f} → {c['mean_b']:7.3f}  "
              f"d {c['d']:+6.3f}  p1 {c['p_onesided']:.3f} p2 {c['p_twosided']:.3f}  {tag}"
              f"{'  完全分离' if c['separated'] else ''}")

    # 臂合并（跨场景，n=6）——只作方向参考
    out["arm_pooled"] = {}
    for arm in ("a", "b", "c"):
        for k in ("mean_sent_len", "share_le12"):
            v = [s["metrics"][k] for s in RES["samples"] if s["arm"] == arm]
            out["arm_pooled"].setdefault(arm, {})[k] = round(mean(v), 4)
    for arm in ("a", "b", "c"):
        print(f"  [合并] {arm}: 句长 {out['arm_pooled'][arm]['mean_sent_len']:.3f} "
              f"≤12 {out['arm_pooled'][arm]['share_le12']:.2f}")

    (R / "stats_n2.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n写入", R / "stats_n2.json")


if __name__ == "__main__":
    main()
