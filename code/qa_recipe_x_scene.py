# -*- coding: utf-8 -*-
"""场景 × 配方 交互：用同配置重复**合并后**的数据做差中差检验（零调用）。

动机：`plans/328` 判"骨架×配方交互不可判定（需 2–2.8 倍预算）"。
但池子里场景 1/4 各有数百篇同配置数据 ⇒ **场景×配方** 这个交互是可以判的，
而且按 `plans/337`（`O3c` 材料主导 1.48×），场景轴才是更该看的那个。

做法：
  · 用 `plans/350/351` 的分组口径（fill+skel+scene_file+model+temperature，排除 head 变体）
  · 对「含 dense 的 8 键 E」与「去掉 dense 的同族」两组，在同一场景内比较
  · 差中差：ΔΔ = (dense_4 − nodense_4) − (dense_1 − nodense_1)
            SE(ΔΔ) = √(SE₁² + SE₂²)，MDE = 2.8·SE(ΔΔ)
  · 终点：长度门 / 干净稿 / 严格 / `O3c` 中位（中位用 bootstrap 不现实，改报两臂中位与合并中位）

用法：python -X utf8 code/qa_recipe_x_scene.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

H_O3C = 55.9
LO, HI = 0.7 * H_O3C, 1.4 * H_O3C
FIELDS = ["len", "Bc", "C", "C2", "C3", "O3", "O3c", "S1", "ci"]

E = "dense,charhook,nobare,nb2,holdobj,zeroana,lema3,seam2"
ND = "charhook,nobare,nb2,holdobj,zeroana,lema3,seam2"


def counts(rows):
    g = c = s = 0
    o3c = []
    low = high = 0
    lens = []
    for r in rows:
        d = dict(zip(FIELDS, r))
        o3c.append(d["O3c"])
        lens.append(d["len"])
        if d["len"] < 600:
            low += 1
        elif d["len"] > 900:
            high += 1
        if 600 <= d["len"] <= 900:
            g += 1
            if d["C3"] == 0:
                c += 1
                if LO <= d["O3c"] <= HI:
                    s += 1
    o3c.sort()
    lens.sort()
    n = len(o3c)
    med = o3c[n // 2] if n % 2 else 0.5 * (o3c[n // 2 - 1] + o3c[n // 2])
    mlen = lens[n // 2] if n % 2 else 0.5 * (lens[n // 2 - 1] + lens[n // 2])
    return dict(n=n, gate=g, clean=c, strict=s, o3c_med=med, low=low, high=high, len_med=mlen)


def se_prop(k, n):
    p = k / n
    return math.sqrt(p * (1 - p) / n)


def main() -> int:
    doc = json.loads((ROOT / "results" / "qa_arm_features.json").read_text(encoding="utf-8"))
    # 收集：场景 → fill → 累计计数
    pool: dict[tuple, dict] = {}
    for tag, arm in doc["arms"].items():
        m = arm["meta"] or {}
        if "v1" in tag or "v2" in tag:      # head 变体排除（meta 不记 head）
            continue
        key = (m.get("scene_file"), m.get("fill"))
        if key[0] is None or key[1] not in (E, ND):
            continue
        c = counts(arm["rows"])
        acc = pool.setdefault(key, dict(n=0, gate=0, clean=0, strict=0, low=0, high=0, _meds=[]))
        for k in ("n", "gate", "clean", "strict", "low", "high"):
            acc[k] += c[k]
        acc["_meds"].append((c["o3c_med"], c["n"]))

    scenes = sorted({k[0] for k in pool})
    print("同配置重复合并后的「含 dense（E）」vs「去 dense」\n")
    print("%-5s %-22s %5s %7s %7s %7s %7s %7s %8s" % ("场景", "配方", "篇数", "<600%", ">900%", "长度门%", "干净%", "严格%", "O3c中位"))
    rows = {}
    for sc in scenes:
        for label, fill in (("E(含dense)", E), ("去dense", ND)):
            k = (sc, fill)
            if k not in pool:
                continue
            a = pool[k]
            n = a["n"]
            med = sorted(m for m, _ in a["_meds"])[len(a["_meds"]) // 2]
            rows[(sc, fill)] = dict(n=n, gate=a["gate"], clean=a["clean"], strict=a["strict"],
                                    g=100 * a["gate"] / n, c=100 * a["clean"] / n,
                                    s=100 * a["strict"] / n, med=med)
            r = rows[(sc, fill)]
            print("%-5s %-22s %5d %6.1f%% %6.1f%% %7.1f%% %7.1f%% %7.1f%% %8.1f"
                  % (sc, label, n, 100 * a["low"] / n, 100 * a["high"] / n,
                     r["g"], r["c"], r["s"], r["med"]))
    print()

    # 差中差：需要至少两个场景同时有两配方
    both = [sc for sc in scenes if (sc, E) in rows and (sc, ND) in rows]
    if len(both) < 2:
        print("只有 %d 个场景同时具备两配方，无法做差中差。" % len(both))
        return 0

    print("场景内对比（Δ = 含dense − 去dense）与差中差")
    deltas = {}
    for sc in both:
        e, d = rows[(sc, E)], rows[(sc, ND)]
        for name, k in (("长度门", "gate"), ("干净稿", "clean"), ("严格", "strict")):
            pe, pd = e[k] / e["n"], d[k] / d["n"]
            delta = 100 * (pe - pd)
            se = 100 * math.sqrt(se_prop(e[k], e["n"]) ** 2 + se_prop(d[k], d["n"]) ** 2)
            md = 2.8 * se
            deltas.setdefault(name, {})[sc] = (delta, se, md)
            print("  场景 %-3s %-6s Δ=%+6.2fpp  SE=%5.2f  MDE=%5.2f  %s"
                  % (sc, name, delta, se, md,
                     ("超 MDE" if abs(delta) > md else "未超 MDE") + ("，CI 排除 0" if abs(delta) > 1.96 * se else "，CI 含 0")))
    print()

    for name, per in deltas.items():
        scs = sorted(per)
        for i in range(len(scs)):
            for j in range(i + 1, len(scs)):
                s1, s2 = scs[i], scs[j]
                d1, se1, _ = per[s1]
                d2, se2, _ = per[s2]
                dd = d2 - d1
                se = math.sqrt(se1 ** 2 + se2 ** 2)
                md = 2.8 * se
                verdict = "✅ 交互超 MDE 且 CI 排除 0" if abs(dd) > md and abs(dd) > 1.96 * se else (
                    "⚠️ CI 排除 0 但未超 MDE" if abs(dd) > 1.96 * se else "❌ CI 含 0，未能证明交互")
                print("  差中差 %-6s 场景%s − 场景%s = %+6.2fpp  SE=%5.2f  MDE=%5.2f  %s"
                      % (name, s2, s1, dd, se, md, verdict))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


