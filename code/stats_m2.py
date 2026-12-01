#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""M2 统计：A2（无文风，本会话）vs E（叙事姿态式描述），并做 A2 vs A 漂移检验。

复用 stats.py 的复合距离/置换/Cohen's d 实现（同一套公式，避免两套口径）；
只在"臂集合"与"文件来源"上不同，产物写入 results/stats_m2.json，不动主实验任何文件。

预注册（plans/04-second-adjective.md）：
- 主判据 = 整章口径下 E vs A2，报告双侧 p 与分离方向（两种解释都可能成立，不声明方向）；
- 不做 E vs B（跨会话，模型/温度漂移不可解释）；
- A2 vs A 只作漂移诊断：|A2−A| ≥ 该场景臂内样本 SD 时，本会话的绝对距离不可与 v3 表直接比较。
"""
import json
from pathlib import Path

from stats import ARMS, composite_distance, cohens_d, mean, perm_tests, psd, ssd
from metrics import MAIN_METRICS

ROOT = Path(__file__).resolve().parent.parent
MAIN = json.loads((ROOT / "results" / "results.json").read_text(encoding="utf-8"))
M2 = json.loads((ROOT / "results" / "results_m2.json").read_text(encoding="utf-8"))
BASE = json.loads((ROOT / "results" / "baseline.json").read_text(encoding="utf-8"))

BASES = {"chapters": BASE["chapters"], "windows": BASE["windows"],
         "dialogue": BASE["dialogue_dense"], "action": BASE["action_dense"]}
SCENES = {"dialogue": "dialogue", "combat": "action"}   # 场景匹配口径的键（BASES 里 dense 类的键分别是 dialogue/action）

# 臂 → 样本
pool = {a: [s for s in MAIN["samples"] if s.get("status") == "ok" and s["arm"] == a] for a in ARMS}
pool["A2"] = [s for s in M2["samples"] if s.get("status") == "ok" and s["arm"] == "A2"]
pool["E"] = [s for s in M2["samples"] if s.get("status") == "ok" and s["arm"] == "E"]

CONTRASTS = [("A2", "E"), ("A", "A2"), ("A", "E")]   # (first, second)，obs = mean(second) - mean(first)

out = {"note": "M2：E = 第二个形容词变体（不点名任何被测量）；A2 = A 的重跑（漂移诊断）",
       "n": {a: len(v) for a, v in pool.items()}, "per_baseline": {}}
fails = []

for mode, base in BASES.items():
    mu, sig = base["mu"], base["sigma"]
    per_scene = {}
    for scene in ("dialogue", "combat"):
        dist = {}
        for a, ss in pool.items():
            if a in ("B", "C", "D") and mode in ("dialogue", "action") and mode != SCENES[scene]:
                # 密集口径下仍算（供对账），但标注不用于结论
                pass
            vals = [composite_distance(s["metrics"], mu, sig) for s in ss if s["scene"] == scene]
            dist[a] = vals
        contrasts = {}
        for a, b in CONTRASTS:
            x, y = dist[a], dist[b]
            if len(x) < 3 or len(y) < 3:
                continue
            obs, p_left, p_right, p_two, min_one, separated = perm_tests(x, y)
            direction = ("不分离" if not separated else
                         (f"分离（{b} 更远）" if obs > 0 else f"分离（{b} 更近）"))
            contrasts[f"{a}_vs_{b}"] = {
                "obs_second_minus_first": obs, "cohens_d": cohens_d(x, y),
                "p_directional": p_left, "p_two_sided": p_two, "p_min_possible": min_one,
                "groups_separated": separated, "separated_direction": direction,
                "values_first": x, "values_second": y,
                "preregistered": False,
                "matched_baseline": (mode == SCENES[scene]) or mode == "chapters",
            }
        metric_means = {a: {k: mean([s["metrics"][k] for s in pool[a] if s["scene"] == scene])
                            for k in MAIN_METRICS} for a in ("A", "A2", "E", "B")}
        sds = {a: (psd(v), ssd(v)) for a, v in dist.items()}
        within = {a: ssd(v) for a, v in dist.items() if a in ("A2", "E")}
        per_scene[scene] = {"mean_distance": {a: mean(v) for a, v in dist.items()},
                            "sd_population": {a: v[0] for a, v in sds.items()},
                            "sd_sample": {a: v[1] for a, v in sds.items()},
                            "contrasts": contrasts, "metric_means": metric_means,
                            "max_within_sd_sample": max(within.values()),
                            "matched_baseline": mode == SCENES[scene]}
    out["per_baseline"][mode] = per_scene

(ROOT / "results" / "stats_m2.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                                encoding="utf-8")

# ---- 控制台摘要（只打结论要用的两个口径 + 漂移） ----
print("样本数:", out["n"])
for mode in ("chapters", "dialogue", "action"):
    print(f"\n[{mode}]")
    for scene in ("dialogue", "combat"):
        ps = out["per_baseline"][mode][scene]
        md = ps["mean_distance"]
        line = "  ".join(f"{a}={md[a]:.4f}" if a in md else "" for a in ("A", "A2", "E", "B"))
        print(f"  {scene:8s} {line}")
        for k, c in ps["contrasts"].items():
            print(f"    {k:8s} obs={c['obs_second_minus_first']:+.4f} d={c['cohens_d']:+.3f} "
                  f"p2={c['p_two_sided']:.2f} p1={c['p_directional']:.2f} "
                  f"{'分离:' + c['separated_direction'] if c['groups_separated'] else '不分离'}"
                  f"{'' if c['matched_baseline'] else ' （非匹配口径，不进结论）'}")


