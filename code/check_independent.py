"""独立复算（不 import stats.py，只用 json + 标准库），用于交叉核对 stats*.json。

复算内容：
  1. 各臂复合距离均值（四口径）
  2. A vs B / A vs C / C vs B 的 Cohen's d 与单侧、双侧精确 p
  3. 逐指标 z 与"1σ 内项数"
若与 stats*.json 不一致，打印差异；一致则输出 PASS。
"""
import itertools
import json
import math
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAIN = ["mean_sent_len", "sent_len_cv", "share_le12", "share_gt35", "dash_per1k", "quote_per1k"]
ARMS = ["A", "B", "C", "D"]

samples = [s for s in json.loads((ROOT / "results/results.json").read_text(encoding="utf-8"))["samples"]
           if s["status"] == "ok"]
base = json.loads((ROOT / "results/baseline.json").read_text(encoding="utf-8"))
BASES = {"chapters": base["chapters"], "windows": base["windows"], "dialogue": base["dialogue_dense"],
         "action": base["action_dense"]}
STATS = {m: json.loads((ROOT / "results" / f).read_text(encoding="utf-8"))
         for m, f in (("chapters", "stats.json"), ("windows", "stats_windows.json"),
                      ("dialogue", "stats_dialogue.json"), ("action", "stats_action.json"))}

fails = []


def dist(metrics, mu, sigma):
    zs = [abs(metrics[k] - mu[k]) / sigma[k] for k in MAIN if sigma.get(k, 0) > 1e-9]
    return sum(zs) / len(zs)


def perm(a, b):
    """返回 (obs=mean(b)-mean(a), p_left, p_right, p_two)。"""
    obs = sum(b) / len(b) - sum(a) / len(a)
    pool, k = a + b, len(a)
    left = right = two = 0
    for comb in itertools.combinations(range(len(pool)), k):
        s = set(comb)
        la = [pool[i] for i in comb]
        lb = [pool[i] for i in range(len(pool)) if i not in s]
        d = sum(lb) / len(lb) - sum(la) / len(la)
        if d <= obs + 1e-12:
            left += 1
        if d >= obs - 1e-12:
            right += 1
        if abs(d) >= abs(obs) - 1e-12:
            two += 1
    n = math.comb(len(pool), k)
    return obs, left / n, right / n, two / n


def cd(a, b):
    sp = math.sqrt(((len(a) - 1) * st.stdev(a) ** 2 + (len(b) - 1) * st.stdev(b) ** 2) / (len(a) + len(b) - 2))
    return (sum(b) / len(b) - sum(a) / len(a)) / sp


for mode, blk in BASES.items():
    mu, sigma = blk["mu"], blk["sigma"]
    for s in samples:
        s["_d_" + mode] = dist(s["metrics"], mu, sigma)

    for scene in ("combat", "dialogue"):
        for arm in ARMS:
            vals = [s["_d_" + mode] for s in samples if s["scene"] == scene and s["arm"] == arm]
            mine = sum(vals) / len(vals)
            theirs = STATS[mode]["per_scene"][scene][arm]["mean_distance"]
            if abs(mine - theirs) > 5e-4:
                fails.append(f"{mode}/{scene}/{arm} 距离 {mine:.4f} vs {theirs}")

        for name, x, y in (("A_vs_B", "A", "B"), ("A_vs_C", "A", "C"), ("C_vs_B", "B", "C")):
            va = [s["_d_" + mode] for s in samples if s["scene"] == scene and s["arm"] == x]
            vb = [s["_d_" + mode] for s in samples if s["scene"] == scene and s["arm"] == y]
            obs, p_left, p_right, p_two = perm(va, vb)
            c = STATS[mode]["per_scene"][scene]["contrasts"][name]
            expect = c["expect"]
            p_dir = c.get("p_directional")
            my_dir = p_right if expect == "+" else p_left
            if abs(obs - c["obs_second_minus_first"]) > 5e-4:
                fails.append(f"{mode}/{scene}/{name} obs {obs:.4f} vs {c['obs_second_minus_first']}")
            if abs(my_dir - p_dir) > 1e-9:
                fails.append(f"{mode}/{scene}/{name} 单侧 p {my_dir:.4f} vs {p_dir}（左尾 {p_left:.4f}）")
            if abs(p_two - c["p_two_sided"]) > 1e-9:
                fails.append(f"{mode}/{scene}/{name} 双侧 p {p_two:.4f} vs {c['p_two_sided']}")
            if abs(cd(va, vb) - c["cohens_d"]) > 5e-3:
                fails.append(f"{mode}/{scene}/{name} d {cd(va, vb):.3f} vs {c['cohens_d']}")

    # 逐指标 z 与对齐计数
    for scene in ("combat", "dialogue"):
        for arm in ARMS:
            rows = [s for s in samples if s["scene"] == scene and s["arm"] == arm]
            n_align = 0
            for k in MAIN:
                v = sum(r["metrics"][k] for r in rows) / len(rows)
                z = (v - mu[k]) / sigma[k]
                if abs(z) < 1:
                    n_align += 1
                theirs = STATS[mode]["per_scene"][scene]["z_by_metric"][arm][k]
                if abs(z - theirs) > 6e-3:
                    fails.append(f"{mode}/{scene}/{arm} z({k}) {z:.3f} vs {theirs}")
            theirs_n = STATS[mode]["per_scene"][scene]["z_by_metric"][arm]["aligned_within_1sd"]
            if n_align != theirs_n:
                fails.append(f"{mode}/{scene}/{arm} 对齐项数 {n_align} vs {theirs_n}")

if fails:
    print(f"不一致 {len(fails)} 处：")
    for f in fails:
        print("  -", f)
else:
    print("PASS：四口径的臂均值距离、四个对比的 obs/d/单侧/双侧 p、逐指标 z 与对齐计数，"
          "均与 stats*.json 一致（独立实现，未 import stats.py）。")

