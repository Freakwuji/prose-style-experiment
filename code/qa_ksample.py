# -*- coding: utf-8 -*-
"""`plans/766`：**压缩 σ 值不值得花 calls？——k 次采样取最接近 750 者（0 calls 先用现有稿模拟）**

原理（`A343`）：长度门的上界只由 σ 决定（`P_max = 2Φ(150/σ) − 1`）。所以任何"压缩 σ"的手段
都能直接换算成门的上界上升。本工具回答：**每篇多采 k−1 份、留最接近 750 的那份**，σ 与长度门各变多少？

两段证据：
1) **k=2 实测**：找**同一批 prompt 的两次独立采样**（同场景、同剂量、文件名一一对应），
   按 index 配对，取 `|len−750|` 更小者 ⇒ 得到 k=2 的真实选择结果（不依赖任何分布假设）。
2) **k≥4 近似**：把该场景所有稿件的 `len − 该篇均值` 作为残差池做 bootstrap，模拟 k 份取最近者。
   标注为近似（假设各篇残差同分布）。

用法：python -X utf8 code/qa_ksample.py
"""
from __future__ import annotations

import json
import math
import os
import random
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G          # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
TARGET, LO, HI = 750, 600, 900


def phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def ceiling(sd: float) -> float:
    return 2 * phi((HI - LO) / 2.0 / sd) - 1 if sd > 0 else 1.0


def meta_sig(tag: str, scene: int):
    """同一 prompt 的判据：meta 里的 skel/scene/pairglue/长度与剂量字段完全一致。
    无 meta 或签名不全 ⇒ 返回 None（不可当同 prompt 对偶）。"""
    d = os.path.join(POOL, tag)
    sig = {}
    keys = ("skel", "scene", "pairglue", "mode", "dose", "len_target", "block", "win")
    mt = 0
    for f in os.listdir(d):
        if not f.endswith(".md.meta.json") or not f.startswith("s%dc" % scene):
            continue
        try:
            m = json.load(open(os.path.join(d, f), encoding="utf-8"))
        except Exception:
            continue
        mt += 1
        for k in keys:
            if k in m:
                sig.setdefault(k, set()).add(str(m[k]))
    if mt == 0 or "skel" not in sig:
        return None
    # 每个字段在本臂内必须唯一，否则说明这一臂混了多种 prompt
    out = {}
    for k, v in sig.items():
        if len(v) > 1:
            return None
        out[k] = next(iter(v))
    return out


def lens(tag: str, scene: int) -> dict:
    d = os.path.join(POOL, tag)
    if not os.path.isdir(d):
        return {}
    pat = re.compile(r"(s%dc\d+)\.md$" % scene)
    out = {}
    for f in os.listdir(d):
        m = pat.match(f)
        if not m:
            continue
        t = open(os.path.join(d, f), encoding="utf-8-sig").read().strip()
        out[m.group(1)] = G.CJK(t)
    return out


def gate(vals) -> float:
    return sum(1 for x in vals if LO <= x <= HI) / len(vals)


def main() -> int:
    random.seed(20261215)
    report = {}
    # 找可以对偶的臂：同场景、同 index 集
    cands = {}
    only = None
    if "--only-pair" in sys.argv:
        i = sys.argv.index("--only-pair")
        only = {sys.argv[i + 1], sys.argv[i + 2]}
    for tag in sorted(os.listdir(POOL)):
        if not tag.startswith("a_"):
            continue
        if only and tag not in only:
            continue
        for sc in (1, 2, 3, 4):
            L = lens(tag, sc)
            if len(L) >= 10:
                sig = meta_sig(tag, sc)
                if sig is None:
                    continue
                cands.setdefault(sc, []).append((tag, L, sig))

    for sc, arms in sorted(cands.items()):
        pairs = []
        for i in range(len(arms)):
            for j in range(i + 1, len(arms)):
                ta, La, sa = arms[i]
                tb, Lb, sb = arms[j]
                if sa != sb:                      # 不同 prompt ⇒ 不是同 prompt 的两次采样
                    continue
                common = sorted(set(La) & set(Lb))
                if len(common) >= 10:
                    pairs.append((ta, tb, common, La, Lb))
        if not pairs:
            continue
        ta, tb, common, La, Lb = max(pairs, key=lambda p: len(p[2]))
        a = [La[k] for k in common]
        b = [Lb[k] for k in common]
        k2 = [x if abs(x - TARGET) <= abs(y - TARGET) else y for x, y in zip(a, b)]
        base = a + b
        row = {
            "scene": sc, "arm_a": ta, "arm_b": tb, "n_pairs": len(common),
            "single": {"mu": round(st.mean(base), 1), "sd": round(st.pstdev(base), 1),
                       "gate": round(gate(base), 3), "ceil": round(ceiling(st.pstdev(base)), 3)},
            "k2_real": {"mu": round(st.mean(k2), 1), "sd": round(st.pstdev(k2), 1),
                        "gate": round(gate(k2), 3), "ceil": round(ceiling(st.pstdev(k2)), 3)},
        }
        # k≥4 近似：bootstrap
        per_prompt = {}
        for k, v in La.items():
            if k in common:
                per_prompt.setdefault(k, []).append(v)
        for k, v in Lb.items():
            if k in common:
                per_prompt.setdefault(k, []).append(v)
        sims = {}
        for kk in (3, 4, 6, 8):
            gates, sds = [], []
            for _ in range(400):
                sel = []
                for idx, vals in per_prompt.items():
                    pool = []
                    for _d in range(kk):
                        pool.append(random.choice(vals))
                    sel.append(min(pool, key=lambda x: abs(x - TARGET)))
                gates.append(gate(sel))
                sds.append(st.pstdev(sel))
            sims[kk] = {"gate": round(st.mean(gates), 3), "sd": round(st.mean(sds), 1),
                        "ceil": round(ceiling(st.mean(sds)), 3)}
        row["k_sim"] = sims
        report[str(sc)] = row

        s1, s2 = row["single"], row["k2_real"]
        print("\n== 场景 %d ｜对偶臂 %s + %s（%d 对）==" % (sc, ta, tb, len(common)))
        print("  k=1：μ %.1f ｜σ %.1f ｜门 %5.1f%% ｜上界 %5.1f%%" %
              (s1["mu"], s1["sd"], 100 * s1["gate"], 100 * s1["ceil"]))
        print("  k=2（实测取最近 750）：μ %.1f ｜σ %.1f ｜门 %5.1f%% ｜上界 %5.1f%%  ⇒ 门 %+.1fpp、σ %+.1f%%"
              % (s2["mu"], s2["sd"], 100 * s2["gate"], 100 * s2["ceil"],
                 100 * (s2["gate"] - s1["gate"]), 100 * (s2["sd"] / s1["sd"] - 1)))
        for kk, v in sims.items():
            print("  k=%d（bootstrap 近似）：σ %.1f ｜门 %5.1f%% ｜上界 %5.1f%%  ⇒ 门 %+.1fpp"
                  % (kk, v["sd"], 100 * v["gate"], 100 * v["ceil"], 100 * (v["gate"] - s1["gate"])))

    # 理论：k 份取最近者的 σ 收缩（正态近似）
    print("\n== 理论参考：k 份 iid 取最接近中心者，σ_k/σ_1（正态近似，蒙特卡洛 20000 次）==")
    for kk in (1, 2, 3, 4, 6, 8, 12):
        tot = []
        for _ in range(20000 // 10):
            draws = [random.gauss(TARGET, 150) for _ in range(kk)]
            tot.append(min(draws, key=lambda x: abs(x - TARGET)))
        print("  k=%2d ⇒ σ_k ≈ %5.1f（σ_1=150）⇒ 门上界 %.1f%%"
              % (kk, st.pstdev(tot), 100 * ceiling(st.pstdev(tot))))

    p = os.path.join(ROOT, "results", "qa_ksample.json")
    json.dump(report, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n→ " + p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
