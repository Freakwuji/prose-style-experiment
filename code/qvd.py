# -*- coding: utf-8 -*-
"""R356：分位向量距离（QVD）阶梯 + 人类噪声底。口径跑前写死在 plans/207o。

QVD = mean(|p_i(arm) - p_i(human)|), p ∈ {10,25,50,75,90}，合并口径（整臂并池后算分位）。
噪声底 = 42 篇人类随机分半 200 次的 QVD 中位数。
"""
from __future__ import annotations

import json
import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import apply_plan as A                       # noqa: E402

R = ROOT / "results"
PS = (0.10, 0.25, 0.50, 0.75, 0.90)


def quant(v: list[int], p: float) -> float:
    v = sorted(v)
    if not v:
        return 0.0
    k = (len(v) - 1) * p
    f = int(k)
    c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)


def qvec(L: list[int]) -> list[float]:
    return [quant(L, p) for p in PS]


def qvd(a: list[int], b: list[int]) -> float:
    qa, qb = qvec(a), qvec(b)
    return sum(abs(x - y) for x, y in zip(qa, qb)) / len(PS)


def lens_of(text: str) -> list[int]:
    return [A.n(s) for p in text.split("\n") if p.strip() for s in A.split_keep(p)]


def main() -> int:
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    hp = [lens_of(it["text"]) for it in corp["human"]]
    H = [x for L in hp for x in L]
    print("人类：%d 篇 %d 句 ｜ 分位 %s"
          % (len(hp), len(H), [round(x, 1) for x in qvec(H)]))

    # 噪声底：人类内部随机分半
    rng = random.Random(20261205)
    idx = list(range(len(hp)))
    draws = []
    for _ in range(200):
        rng.shuffle(idx)
        a = [x for i in idx[:21] for x in hp[i]]
        b = [x for i in idx[21:] for x in hp[i]]
        draws.append(qvd(a, b))
    draws.sort()
    floor = st.median(draws)
    print("噪声底（人类分半 200 次）：QVD 中位 %.2f 字 ｜ 5–95%% 区间 [%.2f, %.2f]"
          % (floor, draws[10], draws[190]))
    if floor > 5.0:
        print("★ P1 触发：噪声底 %.2f > 5.0 ⇒ 指标不可用，本轮只报此结果" % floor)
        return 0

    rows = []
    for d in sorted((R / "gen_v9").iterdir()):
        if not d.is_dir():
            continue
        files = sorted(d.glob("sc*.md"))
        if len(files) < 3:
            continue
        L = [x for f in files for x in lens_of(f.read_text(encoding="utf-8"))]
        if len(L) < 50:
            continue
        rows.append((qvd(L, H), d.name, len(L), qvec(L), max(L)))
    rows.sort()
    print("\n%-12s %7s %5s %7s  %s" % ("臂", "QVD", "句数", "最长", "分位向量"))
    for v, name, n, qv, mx in rows:
        mark = "  ← 不可区分" if v <= floor else ""
        print("%-12s %7.2f %5d %7d  %s%s"
              % (name, v, n, mx, " ".join("%.1f" % x for x in qv), mark))

    good = [r[1] for r in rows if r[0] <= floor]
    print("\nP3：QVD ≤ 噪声底(%.2f) 的臂：%s" % (floor, good or "无"))

    # 旧指标（R346 形状距离）与 QVD 的秩相关
    try:
        import shape_verdict as S
        old = []
        for _v, name, _n, _qv, _mx in rows:
            d = R / "gen_v9" / name
            f = sorted(d.glob("sc1.md"))
            if not f:
                continue
            m = S.m1(f[0].read_text(encoding="utf-8"))
            old.append((name, m))
        print("（秩相关：见下表的旧形状距离）")
        dist = {}
        for name, m in old:
            # R346 形状距离：五项归一化绝对偏差（沿用 shape_verdict 的锚）
            import shape_verdict as SV
            dist[name] = SV.shape_dist(m) if hasattr(SV, "shape_dist") else None
        print("旧指标可用距：", {k: (round(v, 3) if v is not None else None) for k, v in dist.items()})
    except Exception as e:                       # noqa: BLE001
        print("旧指标对比跳过：%s" % e)

    if "--json" in sys.argv:
        p = R / "qvd.json"
        p.write_text(json.dumps({
            "floor": floor, "floor_5_95": [draws[10], draws[190]],
            "human_quantiles": qvec(H),
            "arms": [{"arm": n, "qvd": v, "n": k, "max": mx, "quantiles": qv}
                     for v, n, k, qv, mx in rows],
        }, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
