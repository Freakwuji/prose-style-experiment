# -*- coding: utf-8 -*-
"""`plans/420`：把"场景"当聚类单位，重算合并率的 CI。零额外调用。

用法：python -X utf8 code/qa_scene_cluster.py
"""
from __future__ import annotations

import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS              # noqa: E402
import qa_p3_cvgate as G               # noqa: E402
from qa_compare import wilson          # noqa: E402

POOL = ROOT / "results" / "pool_n19"
PAIRS = {
    1: ("a_p12_v2", "a_q2_s1_b"),
    2: ("a_p17_s2_base", "a_q2_s2_b"),
    3: ("a_p18_s3_base", "a_q2_s3_b"),
    4: ("a_p13_s4_base", "a_q2_s4_b"),
}
K1 = "，、；：,;:"
LO, HI = 39.13, 78.26
SEED = 20261208
NBOOT = 1000


def scene_rows(scene):
    rows = []
    for tag in PAIRS[scene]:
        for f in sorted((POOL / tag).glob("s%dc*.md" % scene)):
            t = f.read_text(encoding="utf-8-sig")
            ft = BS.feat(t)
            rows.append({
                "strict": 1 if (600 <= ft["len"] <= 900 and ft["C3"] == 0 and LO <= ft["O3c"] <= HI) else 0,
                "O3c": ft["O3c"],
                "edge_cv": G.edge_cv(t, K1),
            })
    return rows


SCENES = {s: scene_rows(s) for s in PAIRS}


def pooled(rows_by_scene, key, kind="mean"):
    allv = [r[key] for s in rows_by_scene for r in rows_by_scene[s]]
    return (st.mean(allv) * 100 if key == "strict" else st.median(allv)), len(allv), allv


def cluster_boot(key):
    rnd = random.Random(SEED)
    keys = list(SCENES)
    out = []
    for _ in range(NBOOT):
        pick = [keys[rnd.randrange(len(keys))] for _ in keys]
        v = [r[key] for s in pick for r in SCENES[s]]
        out.append(st.mean(v) * 100 if key == "strict" else st.median(v))
    out.sort()
    return out, st.stdev(out)


def main() -> int:
    print("量         稿级(现行)             场景 boot 90%CI          半宽比(分位/ t 修正)")
    res = {}
    scene_vals = {}
    for key, unit in (("strict", "严格率%"), ("O3c", "O3c 中位"), ("edge_cv", "edge_cv 中位")):
        val, n, allv = pooled(SCENES, key)
        if key == "strict":
            k = int(round(st.mean(allv) * n))
            lo, hi = wilson(k, n)
            doc_hw = 100 * (hi - lo) / 2
            doc_txt = "%.1f%% [%.1f,%.1f]" % (val, 100 * lo, 100 * hi)
        else:
            sd = st.stdev(allv)
            doc_hw = 1.96 * 1.253 * sd / (n ** 0.5)
            doc_txt = "%.3f ±%.3f" % (val, doc_hw)
        dist, sd_mean = cluster_boot(key)          # sd_mean = 4 场景均值的 SE
        lo2, hi2 = dist[int(0.05 * NBOOT)], dist[int(0.95 * NBOOT) - 1]
        scene_vals[key] = [(st.mean([r[key] for r in SCENES[s]]) * 100 if key == "strict"
                            else st.median([r[key] for r in SCENES[s]])) for s in PAIRS]
        sd_scene = st.stdev(scene_vals[key])       # 真正的 σ_场景（4 个场景值）
        t3 = 3.182                                  # t(0.975, df=3)
        hw_t = t3 * sd_mean
        res[key] = dict(val=val, n=n, doc_hw=doc_hw, sd_mean=sd_mean, sd_scene=sd_scene,
                        ci=(lo2, hi2), hw_pct=(hi2 - lo2) / 2, hw_t=hw_t,
                        ratio_pct=((hi2 - lo2) / 2) / doc_hw if doc_hw else float("inf"),
                        ratio_t=hw_t / doc_hw if doc_hw else float("inf"))
        print("%-10s %-22s [%8.3f,%8.3f]   %.2f× / %.2f×"
              % (unit, doc_txt, lo2, hi2, res[key]["ratio_pct"], res[key]["ratio_t"]))
        if key == "strict":
            print("           场景均值 %s ｜ σ_场景 = %.2fpp ｜ SE(均值) = %.2fpp"
                  % (" ".join("%.1f" % v for v in scene_vals[key]), sd_scene, sd_mean))

    s = res["strict"]
    print("\n严格率：稿级半宽 %.2fpp ／ 场景级(分位) %.2fpp（%.2f×）／ 场景级(t₃) %.2fpp（%.2f×）"
          % (s["doc_hw"], s["hw_pct"], s["ratio_pct"], s["hw_t"], s["ratio_t"]))
    k5 = (s["sd_scene"] / (5 / 1.96)) ** 2
    k2 = (s["sd_scene"] / (2 / 1.96)) ** 2
    print("σ_场景 = %.2fpp ⇒ ±5pp 需 %.1f 个场景；±2pp 需 %.0f 个场景" % (s["sd_scene"], k5, k2))

    print("\n【口径修正说明】预注册写的是\"SD_场景 由 bootstrap 分布给出\"——**这是错的**：")
    print("  bootstrap 分布给的是\"4 场景均值的 SE\"，不是 σ_场景。两者差 √4=2 倍以上。")
    print("  本表两种都给出：分位半宽 / t₃ 修正半宽；σ_场景 改用 4 个场景值直接算。")

    print("\nJ1（按预注册的分位口径）：%.2f× ≥2 ⇒ %s ｜（按 t₃ 修正）：%.2f× ⇒ %s"
          % (s["ratio_pct"], "成立" if s["ratio_pct"] >= 2 else "未成立",
             s["ratio_t"], "成立" if s["ratio_t"] >= 2 else "未成立"))
    print("J2：分位 %.2f× / t₃ %.2f× 落在 2–5 倍 ⇒ %s"
          % (s["ratio_pct"], s["ratio_t"],
             "成立" if (2 <= s["ratio_pct"] <= 5 or 2 <= s["ratio_t"] <= 5) else "未成立"))
    print("J3：k*(±5pp)=%.1f ≤20 ⇒ %s ｜ k*(±2pp)=%.0f"
          % (k5, "可达" if k5 <= 20 else "**实际不可达**", k2))
    print("\n注：只有 4 个场景，σ_场景 由 t₃ 支撑但 df=3；4 场景同模板产出 ⇒ 真实异质性很可能更大。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
