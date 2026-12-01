#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""N1 统计：任务形式与姿态对句长分布、八股标记的影响。

预注册（plans/06-next.md）：
  H-N1a  T3（要点扩写）的 ≤12 字句占比 > T1（正文）      → perm_tests(a=T1P1, b=T3P1) 的右尾
  H-N1b  P1（助手）的 neg_assert > P2（作者本人）          → perm_tests(a=T1P2, b=T1P1) 的右尾
探索性（不进结论）：T2 续写的句长；姿态对升华收尾的影响；各格相对体裁带的位置。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from stats import cohens_d, perm_tests  # noqa: E402

R = ROOT / "results"
RES = json.loads((R / "results_n1.json").read_text(encoding="utf-8"))
BASE = json.loads((R / "baseline.json").read_text(encoding="utf-8"))
SS = json.loads((R / "style_space.json").read_text(encoding="utf-8"))
MAIN = ["mean_sent_len", "sent_len_cv", "share_le12", "share_gt35", "dash_per1k", "quote_per1k"]
AU = BASE["chapters"]

# 引号轴必须换成 quote_any 口径：N1 里 17 份有 9 份用「」或 ASCII "，旧口径会算成 0。
# 作者基线的 quote_any 与 σ 在这里现算（不污染 baseline.json）。
from metrics import book_chapters, metrics as _m  # noqa: E402
from stats import mean as _mean, psd as _psd  # noqa: E402
_au_rows = [_m(t) for _n, t in book_chapters()]
AU_QA_MU = _mean([r["quote_any_per1k"] for r in _au_rows])
AU_QA_SD = _psd([r["quote_any_per1k"] for r in _au_rows])
MAIN_N1 = ["mean_sent_len", "sent_len_cv", "share_le12", "share_gt35", "dash_per1k", "quote_any_per1k"]
CELLS = [f"{t}{p}" for t in ("T1", "T2", "T3") for p in ("P1", "P2")]


def vals(cell, metric):
    return [s["metrics"][metric] for s in RES["samples"] if s["id"].startswith(cell + "-")]


def dist(cell):
    """复合距离：五轴用原口径的 μ/σ，引号轴改用 quote_any（作者 μ/σ 现算）。"""
    out = []
    for s in RES["samples"]:
        if not s["id"].startswith(cell + "-"):
            continue
        m = s["metrics"]
        zs = []
        for k in ("mean_sent_len", "sent_len_cv", "share_le12", "share_gt35", "dash_per1k"):
            zs.append(abs(m[k] - AU["mu"][k]) / AU["sigma"][k])
        zs.append(abs(m["quote_any_per1k"] - AU_QA_MU) / AU_QA_SD)
        out.append(sum(zs) / len(zs))
    return out


def contrast(name, a, b, metric, expect):
    """expect='b>a' 或 'b<a'；只报与预注册方向一致的那一尾。"""
    va, vb = vals(a, metric), vals(b, metric)
    obs, p_left, p_right, p_two, min_one, sep = perm_tests(va, vb)
    p = p_right if expect == "b>a" else p_left
    return {"contrast": name, "metric": metric, "expect": expect,
            "mean_a": round(sum(va) / len(va), 4), "mean_b": round(sum(vb) / len(vb), 4),
            "obs_b_minus_a": round(obs, 4), "d": round(cohens_d(va, vb), 3),
            "p_onesided": round(p, 4), "p_twosided": round(p_two, 4),
            "min_attainable_p": round(min_one, 4), "separated": bool(sep),
            "direction_ok": (obs > 0) if expect == "b>a" else (obs < 0)}


def main():
    out = {"design": RES["design"], "prereg": {
        "H-N1a": "T3 的 share_le12 > T1（要点扩写更碎）",
        "H-N1b": "P1 的 neg_assert > P2（助手姿态更爱下定义）"},
        "note": "n=3/格，穷举二分的单侧最小 p=0.10；只报完全分离与效应量，不称显著",
        "cells": {}}

    band = SS["genre_band"]["band"]
    # 引号轴的口径与旧结果不同（只数“”会把「」/ASCII " 算成 0），体裁带成员资格只用
    # 与引号无关的五轴；引号单独用 quote_any_per1k 对作者 quote_any 5.099 比较。
    band_axes = [k for k in MAIN if k != "quote_per1k"]
    for c in CELLS:
        d = dist(c)
        dlg = {}
        for k in MAIN:
            v = vals(c, k)
            dlg[k] = round(sum(v) / len(v), 3)
        outside = [k for k in band_axes if not (band[k][0] <= dlg[k] <= band[k][1])]
        qa = [s["metrics"]["quote_any_per1k"] for s in RES["samples"] if s["id"].startswith(c + "-")]
        dlg["quote_any_per1k"] = round(sum(qa) / len(qa), 3)
        out["cells"][c] = {"mean_distance": round(sum(d) / len(d), 4),
                           "metrics": dlg, "outside_band": outside,
                           "n": len(d)}
        print(f"{c:6s} 距离 {out['cells'][c]['mean_distance']:6.4f}  "
              f"句长 {dlg['mean_sent_len']:6.2f} ≤12 {dlg['share_le12']:5.1f} "
              f">35 {dlg['share_gt35']:5.1f} 引号(any) {dlg['quote_any_per1k']:6.2f} 带外 {outside}")

    out["contrasts"] = [
        contrast("H-N1a T1P1 vs T3P1", "T1P1", "T3P1", "share_le12", "b>a"),
        contrast("H-N1a' T1P1 vs T3P1 句长", "T1P1", "T3P1", "mean_sent_len", "b<a"),
        contrast("H-N1b T1P2 vs T1P1", "T1P2", "T1P1", "neg_assert_per1k", "b>a"),
        contrast("exp T1P1 vs T2P1 距离", "T1P1", "T2P1", "share_le12", "b>a"),
        contrast("exp T1P2 vs T1P1 升华收尾", "T1P2", "T1P1", "ending_summary_per1k", "b>a"),
    ]
    print("\n对比（预注册方向单侧 p）:")
    for c in out["contrasts"]:
        tag = "方向符合" if c["direction_ok"] else "方向相反"
        print(f"  {c['contrast']:28s} {c['metric']:20s} "
              f"{c['mean_a']:7.3f} → {c['mean_b']:7.3f}  d {c['d']:+6.3f}  "
              f"p1 {c['p_onesided']:.3f} p2 {c['p_twosided']:.3f}  {tag}"
              f"{'  完全分离' if c['separated'] else ''}")

    # 姿态合并（P1 vs P2，跨三种任务形式，n=9）
    out["stance_pooled"] = {}
    for k in ("mean_sent_len", "share_le12", "neg_assert_per1k", "ending_summary_per1k"):
        v1 = [s["metrics"][k] for s in RES["samples"] if s["stance"] == "P1"]
        v2 = [s["metrics"][k] for s in RES["samples"] if s["stance"] == "P2"]
        out["stance_pooled"][k] = {"P1": round(sum(v1) / len(v1), 4), "P2": round(sum(v2) / len(v2), 4),
                                   "d": round(cohens_d(v1, v2), 3)}
        print(f"  [合并姿态] {k:22s} P1 {out['stance_pooled'][k]['P1']:7.3f}  "
              f"P2 {out['stance_pooled'][k]['P2']:7.3f}  d {out['stance_pooled'][k]['d']:+6.3f}")

    (R / "stats_n1.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n写入", R / "stats_n1.json")


if __name__ == "__main__":
    main()
