#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""统计检验（手写实现，不依赖 scipy）。

修订记录（响应 docs/review.md 的 S1/S2/M1/M5/M6）：
- 标准差统一：距离与基线用总体 SD（metrics._sd，文档写明），效应量与组内 SD 用样本 SD(ddof=1)；
  Cohen's d 的合并方差只用样本 SD，不再混用两种分母（原实现使 |d| 虚高 1.225 倍）。
- 置换检验同时给单侧与双侧：H1/H2 是预注册的方向性判据，单侧是主判据；双侧并列报。
- 新增 A vs B / A vs C 对比（属**事后**对比，方向未预注册；预注册的只有 H1=C vs B、H2=D vs C）。
- 新增"分离方向"字段：完全分离但方向与预期相反时单独标出（docs/review2.md N2）。
- 新增逐指标 z 分解、契约逐条执行率、指标间相关（复合距离的结构问题）。
- Kruskal-Wallis 只报 H，不做显著性推断（N=12 卡方近似不可靠），并做并列秩修正。
"""
import itertools
import json
import math
import sys
from pathlib import Path

from metrics import (MAIN_METRICS, baseline, window_baseline, dialogue_dense_baseline,
                     action_dense_baseline)

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results" / "results.json"
MODE = ("windows" if "--windows" in sys.argv else
        "dialogue" if "--dialogue" in sys.argv else
        "action" if "--action" in sys.argv else "chapters")
OUT = ROOT / "results" / {"chapters": "stats.json", "windows": "stats_windows.json",
                          "dialogue": "stats_dialogue.json", "action": "stats_action.json"}[MODE]

# 预注册对比（plans/03-experiments.md）：H1 = C vs B、H2 = D vs C。
# A_vs_B / A_vs_C 是事后加的，方向算事后选定，不能称为"预注册方向"。
PREREG = {"C_vs_B": True, "D_vs_C": True, "A_vs_B": False, "A_vs_C": False}

ARMS = ["A", "B", "C", "D"]
CONTRACT_METRICS = ["neg_assert", "dash_clause", "single_sent_para", "ending_summary"]


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def psd(xs):
    """总体标准差（距离用）。"""
    if len(xs) < 2:
        return float("nan")
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / len(xs))


def ssd(xs):
    """样本标准差 ddof=1（效应量与组内方差用）。"""
    if len(xs) < 2:
        return float("nan")
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def composite_distance(m: dict, mu: dict, sigma: dict) -> float:
    zs = [abs(m[k] - mu[k]) / sigma[k] for k in MAIN_METRICS if sigma.get(k, 0) > 1e-9]
    return sum(zs) / len(zs)


def perm_tests(a, b):
    """穷举二分。返回 obs=mean(b)-mean(a)、单侧 p（H1/H2 预期 obs<0）、双侧 p。
    单侧计数：观测值落在"比它更负或相等"的分布里有多少个。"""
    obs = mean(b) - mean(a)
    pool = list(a) + list(b)
    n_a = len(a)
    diffs = []
    for idx in itertools.combinations(range(len(pool)), n_a):
        left = [pool[i] for i in idx]
        right = [pool[i] for i in range(len(pool)) if i not in idx]
        diffs.append(mean(right) - mean(left))
    tol = 1e-12
    p_left = sum(1 for d in diffs if d <= obs + tol) / len(diffs)     # 负向尾
    p_right = sum(1 for d in diffs if d >= obs - tol) / len(diffs)    # 正向尾
    p_two = sum(1 for d in diffs if abs(d) >= abs(obs) - tol) / len(diffs)
    min_one = 1.0 / len(diffs)
    # obs<0 时 a 更大，完全分离 = a 的最小值大于 b 的最大值
    separated = (max(b) < min(a)) if obs < 0 else (max(a) < min(b))
    return obs, p_left, p_right, p_two, min_one, separated


def cohens_d(a, b):
    """(mean(b)-mean(a)) / 合并样本 SD。"""
    m1, m2 = mean(a), mean(b)
    s1, s2 = ssd(a), ssd(b)
    sp = math.sqrt(((len(a) - 1) * s1 ** 2 + (len(b) - 1) * s2 ** 2) / (len(a) + len(b) - 2))
    return (m2 - m1) / sp if sp > 1e-12 else float("nan")


def kruskal_wallis(groups: dict):
    allv = [(v, g) for g, vs in groups.items() for v in vs]
    n = len(allv)
    allv.sort(key=lambda t: t[0])
    ranks = []
    i = 0
    tie_term = 0.0
    while i < n:
        j = i
        while j + 1 < n and allv[j + 1][0] == allv[i][0]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for _ in range(i, j + 1):
            ranks.append(avg)
        t = j - i + 1
        if t > 1:
            tie_term += t ** 3 - t
        i = j + 1
    rank_sum = {g: 0.0 for g in groups}
    for k, (_, g) in enumerate(allv):
        rank_sum[g] += ranks[k]
    H = 12.0 / (n * (n + 1)) * sum(rank_sum[g] ** 2 / len(vs) for g, vs in groups.items() if vs) - 3 * (n + 1)
    corr = 1.0 - tie_term / (n ** 3 - n) if n > 1 else 1.0
    return H, (H / corr if corr > 0 else float("nan")), len([g for g, vs in groups.items() if vs]) - 1, n


def main():
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    samples = [s for s in data["samples"] if s.get("status") == "ok"]
    base = {"chapters": baseline, "windows": window_baseline, "dialogue": dialogue_dense_baseline,
            "action": action_dense_baseline}[MODE]()
    mu, sigma = base["mu"], base["sigma"]
    for s in samples:
        s["distance"] = composite_distance(s["metrics"], mu, sigma)

    report = {"baseline_mode": MODE, "baseline_n": base.get("n_windows") or len(base.get("chapters", [])),
              "baseline": {"mu": mu, "sigma": sigma}, "per_scene": {}}

    for scene in sorted({s["scene"] for s in samples}):
        grab = lambda arm: [s["distance"] for s in samples if s["scene"] == scene and s["arm"] == arm]
        block = {a: {"n": len(grab(a)), "mean_distance": round(mean(grab(a)), 4),
                     "sd_sample": round(ssd(grab(a)), 4), "values": [round(v, 4) for v in grab(a)]}
                 for a in ARMS}

        H, Hc, df, n = kruskal_wallis({a: grab(a) for a in ARMS})
        block["kruskal_wallis"] = {"H": round(H, 3), "H_tie_corrected": round(Hc, 3), "df": df, "n": n,
                                  "note": "只报统计量；N=12 时卡方近似不可靠，不做显著性推断"}

        contrasts = {}
        # 预注册方向：A_vs_B 预期 B 更远（正）；C_vs_B 预期 C 更近（负）；D_vs_C 预期 D 更近（负）
        for name, x, y, expect in (("A_vs_B", "A", "B", "+"), ("A_vs_C", "A", "C", "-"), ("C_vs_B", "B", "C", "-"), ("D_vs_C", "C", "D", "-")):
            obs, p_left, p_right, p_two, min1, sep = perm_tests(grab(x), grab(y))
            p_dir = p_right if expect == "+" else p_left
            if not sep:
                sep_dir = "不分离"
            elif (obs < 0) == (expect == "-"):
                sep_dir = "支持预期"
            else:
                sep_dir = "反对预期"
            contrasts[name] = {"expect": expect, "preregistered": PREREG[name],
                               "obs_second_minus_first": round(obs, 4),
                               "p_directional": round(p_dir, 4), "p_left": round(p_left, 4),
                               "p_right": round(p_right, 4), "p_two_sided": round(p_two, 4),
                               "min_possible_directional": round(min1, 4),
                               "groups_separated": bool(sep), "separated_direction": sep_dir,
                               "cohens_d": round(cohens_d(grab(x), grab(y)), 3)}
        block["contrasts"] = contrasts
        block["family_of_4_tests_bonferroni_alpha"] = 0.0125

        # 逐指标 z 分解（哪几项被对齐、哪几项被推远）
        ztab = {}
        for a in ARMS:
            rows = [s for s in samples if s["scene"] == scene and s["arm"] == a]
            z = {}
            for k in MAIN_METRICS:
                v = mean([r["metrics"][k] for r in rows])
                z[k] = round((v - mu[k]) / sigma[k], 3) if sigma.get(k) else None
            z["aligned_within_1sd"] = sum(1 for k in MAIN_METRICS if z.get(k) is not None and abs(z[k]) < 1)
            z["of_metrics"] = len(MAIN_METRICS)
            ztab[a] = z
        block["z_by_metric"] = ztab

        # 契约逐条执行率（可测的 4 条 + 长度/段长旁证）
        ct = {}
        for a in ARMS:
            rows = [s for s in samples if s["scene"] == scene and s["arm"] == a]
            ct[a] = {k: round(mean([r["metrics"][k] for r in rows]), 3) for k in CONTRACT_METRICS}
            ct[a]["chars_mean"] = round(mean([r["metrics"]["chars"] for r in rows]), 1)
            ct[a]["para_mean_len"] = round(mean([r["metrics"]["para_mean_len"] for r in rows]), 1)
        for a in ARMS:
            rows_a = [s for s in samples if s["scene"] == scene and s["arm"] == a]
            ct[a].update({k + "_per1k": round(mean([r["metrics"].get(k + "_per1k", 0) for r in rows_a]), 3)
                          for k in CONTRACT_METRICS})
        ct["author_baseline"] = {k: round(mu.get(k, 0), 3) for k in CONTRACT_METRICS}
        ct["author_baseline_per1k"] = {k + "_per1k": round(mu.get(k + "_per1k", 0), 3) for k in CONTRACT_METRICS}
        block["contracts"] = ct

        within = [ssd(grab(a)) for a in ARMS if len(grab(a)) > 1]
        # 第一版只算"相对 A 的差"，T5 表头"臂间最大差"名不副实；
        # 改成六对臂全组合，并报出最大差来自哪一对。
        pairs = [(x, y, abs(block[y]["mean_distance"] - block[x]["mean_distance"]))
                 for i, x in enumerate(ARMS) for y in ARMS[i + 1:]]
        bp = max(pairs, key=lambda q: q[2])
        block["h3_variance_check"] = {
            "max_within_sd_sample": round(max(within), 4),
            "max_between_diff_all_pairs": round(bp[2], 4),
            "max_between_pair": f"{bp[0]} vs {bp[1]}",
            "between_vs_A": [round(abs(block[a]["mean_distance"] - block["A"]["mean_distance"]), 4)
                             for a in ARMS if a != "A"],
            "h3_holds_if_within_ge_between": bool(max(within) >= bp[2])}
        report["per_scene"][scene] = block

    # 指标间相关（复合距离的结构问题：6 项是否独立）
    import statistics
    def corr(k1, k2):
        xs = [s["metrics"][k1] for s in samples]
        ys = [s["metrics"][k2] for s in samples]
        mx, my = mean(xs), mean(ys)
        num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        den = math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
        return round(num / den, 3) if den else None

    report["metric_correlations"] = {
        "mean_sent_len~share_le12": corr("mean_sent_len", "share_le12"),
        "mean_sent_len~share_gt35": corr("mean_sent_len", "share_gt35"),
        "sent_len_cv~share_le12": corr("sent_len_cv", "share_le12"),
        "dash_per1k~quote_per1k": corr("dash_per1k", "quote_per1k"),
        "share_le12~share_gt35": corr("share_le12", "share_gt35"),
    }

    # 场景内相关（评审 N7：CV 的相关是场景依赖的，池化会掩盖符号翻转）
    def corr_in(scene, k1, k2):
        rows = [s for s in samples if s["scene"] == scene]
        xs = [r["metrics"][k1] for r in rows]
        ys = [r["metrics"][k2] for r in rows]
        mx, my = mean(xs), mean(ys)
        num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        den = math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
        return round(num / den, 3) if den else None

    report["metric_correlations_within_scene"] = {
        sc: {"mean_sent_len~share_le12": corr_in(sc, "mean_sent_len", "share_le12"),
             "sent_len_cv~share_le12": corr_in(sc, "sent_len_cv", "share_le12")}
        for sc in sorted({s["scene"] for s in samples})
    }

    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({s: {"arms": {a: report["per_scene"][s][a]["mean_distance"] for a in ARMS},
                          "contrasts": report["per_scene"][s]["contrasts"]}
                      for s in report["per_scene"]}, ensure_ascii=False, indent=2))
    print(f"\n写入 {OUT}")


if __name__ == "__main__":
    main()



