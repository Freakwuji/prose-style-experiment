#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""风格空间：AI 样本离"目标作者"近，还是离"一般中文科幻（刘慈欣合集）"近？

这是效度检查，不需要新生成。

关键方法论问题：**两套基线的 σ 不同**，直接用各自的 σ 算复合距离不可比——刘慈欣语料大而杂
（41 部作品、含短篇与三体三部曲），σ 系统性偏大（等长窗口均句长 σ 11.715 vs 作者 7.666），
除以更大的 σ 会让距离显得更小。所以本脚本给两种算法：

  d_own    = mean_k |x_k − μ_k| / σ_k          （各自口径，用于对齐既有报告）
  d_common = mean_k |x_k − μ_k| / σ_author,k   （统一用作者 σ，只让 μ 不同 → 可比）

结论以 d_common 为准。另附八股类检测器在三方文本上的每千字基率。
"""
import json
from pathlib import Path

from metrics import (CONTRACT_DENSITY, CONTRACT_METRICS, MAIN_METRICS, book_chapters, metrics)
from stats import mean

ROOT = Path(__file__).resolve().parent.parent
AUTH = json.loads((ROOT / "results" / "baseline.json").read_text(encoding="utf-8"))
LIU = json.loads((ROOT / "results" / "corpus_liu.json").read_text(encoding="utf-8"))
M1 = json.loads((ROOT / "results" / "results.json").read_text(encoding="utf-8"))
M2 = json.loads((ROOT / "results" / "results_m2.json").read_text(encoding="utf-8"))
M3 = json.loads((ROOT / "results" / "results_m3.json").read_text(encoding="utf-8"))

LIU_KEY = {"dialogue_dense": "dialogue_dense", "action_dense": "action_dense",
           "chapters": "works", "windows": "windows"}
SCENE_BASE = {"dialogue": "dialogue_dense", "combat": "action_dense"}
LB = LIU["baselines"]


def d_own(m, base):
    return mean([abs(m[k] - base["mu"][k]) / base["sigma"][k] for k in MAIN_METRICS])


def d_common(m, mu, sigma):
    return mean([abs(m[k] - mu[k]) / sigma[k] for k in MAIN_METRICS])


samples = []
for src, tag in ((M1, "主实验"), (M2, "M2"), (M3, "M3")):
    for s in src["samples"]:
        if s.get("status") == "ok":
            samples.append({"id": s["id"], "arm": s["arm"], "scene": s["scene"],
                            "metrics": s["metrics"], "batch": tag})

rows = []
for s in samples:
    kb = SCENE_BASE[s["scene"]]
    ab, lb = AUTH[kb], LB[LIU_KEY[kb]]
    sg = ab["sigma"]
    rows.append({
        "id": s["id"], "arm": s["arm"], "scene": s["scene"], "batch": s["batch"],
        "chars": s["metrics"]["chars"],
        "d_author_own": d_own(s["metrics"], ab),
        "d_liu_own": d_own(s["metrics"], lb),
        "d_author": d_common(s["metrics"], ab["mu"], sg),
        "d_liu": d_common(s["metrics"], lb["mu"], sg),
    })
for r in rows:
    r["diff"] = r["d_liu"] - r["d_author"]        # >0 → 更近作者（统一 σ 口径）
    r["diff_own"] = r["d_liu_own"] - r["d_author_own"]

by_arm = {}
for arm in sorted({r["arm"] for r in rows}):
    sub = [r for r in rows if r["arm"] == arm]
    by_arm[arm] = {
        "n": len(sub),
        "d_author": mean([r["d_author"] for r in sub]),
        "d_liu": mean([r["d_liu"] for r in sub]),
        "diff": mean([r["diff"] for r in sub]),
        "frac_closer_to_author": round(sum(1 for r in sub if r["diff"] > 0) / len(sub), 3),
        "d_author_own": mean([r["d_author_own"] for r in sub]),
        "d_liu_own": mean([r["d_liu_own"] for r in sub]),
        "diff_own": mean([r["diff_own"] for r in sub]),
    }

# 参照点：作者章节、刘慈欣作品各自用统一 σ 的两个距离
author_rows = [{"name": n, "metrics": metrics(t)} for n, t in book_chapters()]
auth_ref = {
    "d_author": mean([d_common(r["metrics"], AUTH["chapters"]["mu"], AUTH["chapters"]["sigma"])
                      for r in author_rows]),
    "d_liu": mean([d_common(r["metrics"], LB["works"]["mu"], AUTH["chapters"]["sigma"])
                   for r in author_rows]),
}
liu_ref = {
    "d_self": mean([d_common(w, LB["works"]["mu"], AUTH["chapters"]["sigma"]) for w in LIU["per_work"]]),
    "d_author": mean([d_common(w, AUTH["chapters"]["mu"], AUTH["chapters"]["sigma"]) for w in LIU["per_work"]]),
}

sigma_table = {k: {m: {"author": AUTH[a]["sigma"].get(m), "liu": LB[LIU_KEY[a]]["sigma"].get(m)}
                   for m in MAIN_METRICS} for k, a in
               (("chapters", "chapters"), ("windows", "windows"),
                ("dialogue_dense", "dialogue_dense"), ("action_dense", "action_dense"))}

# 八股类检测器：只取每千字密度
from corpus_liu import parse_works  # noqa: E402

works, _info = parse_works()
pools = {
    "author": "\n".join(t for _n, t in book_chapters()),
    "liu": "\n".join(w["text"] for w in works),
    "ai": "\n".join((ROOT / s["sample_file"]).read_text(encoding="utf-8")
                    for src in (M1, M2, M3) for s in src["samples"] if s.get("status") == "ok"),
}
DET = [k for k in list(CONTRACT_METRICS) + list(CONTRACT_DENSITY) if k.endswith("_per1k")]
DET += ["ai_word_per1k", "quote_per1k", "mean_sent_len"]
det = {k: {name: metrics(txt)[k] for name, txt in pools.items()} for k in DET}
det["_chars"] = {name: len(txt) for name, txt in pools.items()}

out = {
    "note": "d_common 统一用作者 σ，只让 μ 不同，因此两列可比；d_own 为各自 σ 口径（沿用既有报告）",
    "n_samples": len(rows), "sigma_by_corpus": sigma_table,
    "by_arm": by_arm, "author_chapters_common": auth_ref, "liu_works_common": liu_ref,
    "detectors_per1k": det,
    "samples": [{k: round(v, 4) if isinstance(v, float) else v for k, v in r.items()} for r in rows],
}
dest = ROOT / "results" / "style_space.json"
dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

print(f"样本 {len(rows)}（统一 σ 口径）")
print(f"  作者章节：离自己 {auth_ref['d_author']:.4f}  离刘慈欣 {auth_ref['d_liu']:.4f}")
print(f"  刘慈欣作品：离自己 {liu_ref['d_self']:.4f}  离作者 {liu_ref['d_author']:.4f}")
print("\n[按臂] 离作者 / 离刘 / 差值(>0=更近作者) / 更近作者比例   ｜各自σ口径的差值")
for arm, v in by_arm.items():
    print(f"  {arm:3s} n={v['n']:2d}  {v['d_author']:.4f}  {v['d_liu']:.4f}  "
          f"{v['diff']:+.4f}  {v['frac_closer_to_author']:.2f}   ｜{v['diff_own']:+.4f}")
print("\n[检测器] 每千字")
for k, v in det.items():
    if k == "_chars":
        continue
    print(f"  {k:24s} 作者 {v['author']:8.3f}   刘慈欣 {v['liu']:8.3f}   AI {v['ai']:8.3f}")
print(f"\n写入 {dest}")
