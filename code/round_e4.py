# -*- coding: utf-8 -*-
"""E4：Δ 是「文体问题」还是「题材问题」？——逐份相关（零生成成本，只读）。

背景：E2 显示 r26 的 Δ 贡献里，第 2–5 位是「里/上/两/没」这类**带内容的**字，
不像纯文体虚词。若 Δ 与「方位词密度」强相关，则 1a 的 Δ≤0.885 同时卡住题材，
换个场景包比放宽约束更有效。

做法：对 12 份 r26 逐份算
  - Δ（对参考池画像）
  - 方位词密度：(里+上+中+下) 每千字 —— 题材代理（场景都在具体处所里）
  - 逗号每句 —— 文体代理（分句密度）
然后 Spearman 相关 + 按 Δ 排序的明细表。

用法：python code\round_e4.py
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.stdout.reconfigure(encoding="utf-8")

import run_batch as RB  # noqa: E402
from batch import mfw_profile, n_chars  # noqa: E402
from metrics import sentences  # noqa: E402

RES = RB.RES
DIRS = "里上中下"
SCENE = {
    "s1n4": "地质所标本间", "s2n4": "海上钻井平台", "s3n4": "轨道观测舱",
    "s4n4": "高原射电阵", "s5n4": "沙漠气象站", "s6n4": "干船坞",
    "s7n4": "植物实验室", "s8n4": "城市地下管廊", "s9n4": "极地科考站",
    "s10n4": "计算中心", "s11n4": "煤矿井下", "s12n4": "县城水产市场",
}


def ref_windows():
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = RB.split_works(RB.SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    return RB.author_windows(pools["reference"]["nums"], by)


def freqs(text, vocab):
    L = max(1, n_chars(text))
    cnt = {ch: 0 for ch in vocab}
    for ch in text:
        if ch in cnt:
            cnt[ch] += 1
    return np.array([cnt[ch] / L for ch in vocab], dtype=float)


def spearman(x, y):
    def rank(v):
        o = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        for pos, i in enumerate(o):
            r[i] = pos + 1.0
        return r
    rx, ry = rank(list(x)), rank(list(y))
    rx, ry = np.array(rx), np.array(ry)
    rx -= rx.mean()
    ry -= ry.mean()
    return float((rx @ ry) / (np.linalg.norm(rx) * np.linalg.norm(ry)))


def main() -> int:
    wins = ref_windows()
    vocab = mfw_profile(wins, 60)
    X = np.vstack([freqs(w, vocab) for w in wins])
    mu, sd = X.mean(0), X.std(0, ddof=0)
    sd = np.where(sd == 0, 1e-9, sd)

    ref_dir = np.mean([sum(w.count(c) for c in DIRS) / max(1, n_chars(w)) * 1000
                       for w in wins])
    ref_com = np.mean([w.count("，") / max(1, len(sentences(w))) for w in wins])

    rows = []
    for p in sorted((RES / "samples_r26").glob("*.md")):
        t = p.read_text(encoding="utf-8")
        d = np.abs(freqs(t, vocab) - mu) / sd
        dirs = sum(t.count(c) for c in DIRS) / n_chars(t) * 1000
        com = t.count("，") / max(1, len(sentences(t)))
        rows.append((p.stem, SCENE.get(p.stem, "?"), d.mean(), dirs, com))
    rows.sort(key=lambda r: r[2])

    print("== E4 逐份：Δ 与题材/文体代理")
    print(f"   参考池：方位词 {ref_dir:.1f}/千字，逗号 {ref_com:.2f}/句，Δ 留一中位 0.759")
    print(f"   {'份':<8}{'场景':<14}{'Δ':>7}{'方位/千字':>11}{'逗号/句':>9}")
    for stem, sc, d, dr, cm in rows:
        print(f"   {stem:<8}{sc:<14}{d:>7.3f}{dr:>11.1f}{cm:>9.2f}")

    d_all = [r[2] for r in rows]
    dr_all = [r[3] for r in rows]
    cm_all = [r[4] for r in rows]
    print(f"\n   Spearman(Δ, 方位词密度) = {spearman(d_all, dr_all):+.3f}  (n=12)")
    print(f"   Spearman(Δ, 逗号每句)   = {spearman(d_all, cm_all):+.3f}  (n=12)")

    # 场景二分（技术/科考 vs 劳作/市井），由场景名判定，独立于 Δ
    TECH = {"轨道观测舱", "高原射电阵", "沙漠气象站", "植物实验室",
            "城市地下管廊", "极地科考站", "计算中心"}
    a = [r[2] for r in rows if r[1] in TECH]
    b = [r[2] for r in rows if r[1] not in TECH]
    print(f"\n   技术/科考场景 n={len(a)}  Δ 中位 {np.median(a):.3f}  {sorted(round(x,3) for x in a)}")
    print(f"   劳作/市井场景 n={len(b)}  Δ 中位 {np.median(b):.3f}  {sorted(round(x,3) for x in b)}")
    print(f"   差值 {np.median(b) - np.median(a):+.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
