#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""M3 统计：对话场景的锚段重抽（C2）与契约增量（D2），外加同提示词第三次生成（A3）的漂移。

复用 stats.py 的复合距离 / 穷举置换 / Cohen's d（同一套公式），产物写 results/stats_m3.json。

预注册（plans/05-m3-m4.md，先于分析写出）：
- H3a：A3 vs C2，方向 = C2 更近（obs = mean(C2) − mean(A3) < 0）；
- H3b：C2 vs D2，方向 = D2 更近（obs = mean(D2) − mean(C2) < 0），obs > 0 为反预期；
- 漂移：A3 vs A2、A3 vs A（两者都是"无文风块"的同一条提示词，只是会话不同）；
- 不比较 C2 与 C（跨会话，绝对距离不可比）。
"""
import json
from pathlib import Path

from metrics import MAIN_METRICS
from stats import composite_distance, cohens_d, mean, perm_tests

ROOT = Path(__file__).resolve().parent.parent
MAIN = json.loads((ROOT / "results" / "results.json").read_text(encoding="utf-8"))
M2 = json.loads((ROOT / "results" / "results_m2.json").read_text(encoding="utf-8"))
M3 = json.loads((ROOT / "results" / "results_m3.json").read_text(encoding="utf-8"))
BASE = json.loads((ROOT / "results" / "baseline.json").read_text(encoding="utf-8"))

BASES = {"chapters": BASE["chapters"], "dialogue_dense": BASE["dialogue_dense"]}
SCENE = "dialogue"
PREREG = {"A3_vs_C2": True, "C2_vs_D2": True, "A3_vs_A2": False, "A3_vs_A": False}
CONTRASTS = [("A3", "C2"), ("C2", "D2"), ("A3", "A2"), ("A3", "A")]


def ok(res, arm):
    return [s for s in res["samples"] if s.get("status") == "ok" and s["arm"] == arm]


pool = {"A3": ok(M3, "A3"), "C2": ok(M3, "C2"), "D2": ok(M3, "D2"),
        "A": ok(MAIN, "A"), "A2": ok(M2, "A2")}
for k in pool:
    pool[k] = [s for s in pool[k] if s["scene"] == SCENE]

out = {"note": "M3：对话场景锚段重抽（C2 代表性锚段）与契约增量（D2），A3 = 同提示词第三次生成",
       "scene": SCENE, "arms": ["A3", "C2", "D2"], "prereg": PREREG,
       "n": {a: len(v) for a, v in pool.items()}, "per_baseline": {}}

for mode, base in BASES.items():
    mu, sig = base["mu"], base["sigma"]
    dist = {a: [composite_distance(s["metrics"], mu, sig) for s in ss] for a, ss in pool.items()}
    contrasts = {}
    for a, b in CONTRASTS:
        x, y = dist[a], dist[b]
        obs, p_left, p_right, p_two, min_one, separated = perm_tests(x, y)
        if separated:
            dirn = f"分离（{b} 更远）" if obs > 0 else f"分离（{b} 更近）"
        else:
            dirn = "不分离"
        exp_negative = a in ("A3", "C2")  # H3a/H3b 都预注册后臂更近（obs<0）
        if exp_negative and separated:
            verdict = "支持预期" if obs < 0 else "反对预期"
        else:
            verdict = "—"
        contrasts[f"{a}_vs_{b}"] = {
            "obs_second_minus_first": obs, "cohens_d": cohens_d(x, y),
            "p_directional": p_left, "p_two_sided": p_two, "p_min_possible": min_one,
            "groups_separated": separated, "separation_direction": dirn,
            "preregistered": PREREG[f"{a}_vs_{b}"], "verdict": verdict,
        }
    metric_means = {a: {k: mean([s["metrics"][k] for s in ss]) for k in MAIN_METRICS} for a, ss in pool.items()}
    out["per_baseline"][mode] = {
        "mean_distance": {a: mean(v) for a, v in dist.items()},
        "sd_population": {a: (sum((x - mean(v)) ** 2 for x in v) / len(v)) ** 0.5 for a, v in dist.items()},
        "metric_means": metric_means,
        "contrasts": contrasts,
        "order": sorted(dist, key=lambda a: mean(dist[a])),
    }

dest = ROOT / "results" / "stats_m3.json"
dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

print(f"样本数: {out['n']}")
for mode in BASES:
    ps = out["per_baseline"][mode]
    print(f"\n[{mode}]")
    print("  距离: " + "  ".join(f"{a}={ps['mean_distance'][a]:.4f}" for a in ("A3", "A2", "A", "C2", "D2")))
    for key, c in ps["contrasts"].items():
        tag = "预注册" if c["preregistered"] else "漂移"
        print(f"  {key:10s} obs={c['obs_second_minus_first']:+.4f} d={c['cohens_d']:+.3f} "
              f"p1={c['p_directional']:.3f} p2={c['p_two_sided']:.3f} "
              f"{c['separation_direction']} [{tag}/{c['verdict']}]")
print(f"\n写入 {dest}")
