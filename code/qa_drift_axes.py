# -*- coding: utf-8 -*-
"""漂移词典的**连续轴扩展**：把 351 只做了 4 个终点，补到全部 8 个轴（零调用）。

`plans/351` §四 第 4 条自己写明「未覆盖 `S1`/`C`/`Bc`/`ci`，可零成本扩展」。
本脚本对 7 个连续轴（`len`/`O3c`/`S1`/`C2`/`C`/`Bc`/`ci`）做同一套批间一致性检验：
  对每个同配置重复组，取各臂**中位数**，`SE ≈ 1.253·σ/√n`（σ 取 `plans/315` 的批内 SD 中位），
  `Q = Σ((m_i − m̄)/SE_i)²`，`df = 臂数−1`，阈值 `df + 1.96·√(2df)`。

**为什么要做**：本线很多杠杆（`seam2`/`charhook`/`repeatname`）的判决建立在 `S1`/`C`/`O3c` 上，
若这些轴跨批会漂，则那些"同窗 A/B"结论的可迁移性就打了折扣。351 只背书了 4 个终点。

用法：python -X utf8 code/qa_drift_axes.py --min 60
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

FIELDS = ["len", "Bc", "C", "C2", "C3", "O3", "O3c", "S1", "ci"]
# plans/315：各轴"每臂批内 SD"的中位（C3 是二值为主，不在此列）
SIGMA = dict(len=162.6, O3c=16.09, S1=35.08, C2=79.6, C=1.73, Bc=2.60, ci=30.89)
AXES = ["len", "O3c", "S1", "C2", "C", "Bc", "ci"]
MED_FACTOR = 1.253


def med(xs):
    xs = sorted(xs)
    n = len(xs)
    return xs[n // 2] if n % 2 else 0.5 * (xs[n // 2 - 1] + xs[n // 2])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, default=60)
    ap.add_argument("--minarms", type=int, default=2)
    a = ap.parse_args()

    doc = json.loads((ROOT / "results" / "qa_arm_features.json").read_text(encoding="utf-8"))

    def sd(xs):
        n = len(xs)
        if n < 2:
            return 0.0
        mu = sum(xs) / n
        return (sum((x - mu) ** 2 for x in xs) / (n - 1)) ** 0.5

    # 关键：σ 必须用**该场景自己的**批内 SD 中位，不能用全局。
    # 否则若某场景本身方差更大，它的 SE 被低估 ⇒ Q 被系统性放大 ⇒ 假"漂移"。
    scene_sigma: dict[tuple, float] = {}
    for _tag, arm in doc["arms"].items():
        m = arm.get("meta") or {}
        if len(arm["rows"]) < a.min or re.search(r"v1|v2", _tag):
            continue
        cols = {ax: [dict(zip(FIELDS, r))[ax] for r in arm["rows"]] for ax in AXES}
        for ax in AXES:
            scene_sigma.setdefault((m.get("scene_file"), ax), []).append(sd(cols[ax]))
    scene_sigma = {k: med(v) for k, v in scene_sigma.items()}

    groups: dict[tuple, list] = {}
    for tag, arm in doc["arms"].items():
        m = arm.get("meta") or {}
        if len(arm["rows"]) < a.min or re.search(r"v1|v2", tag):
            continue
        vals = {ax: med([dict(zip(FIELDS, r))[ax] for r in arm["rows"]]) for ax in AXES}
        key = (m.get("fill"), m.get("skel"), m.get("scene_file"))
        groups.setdefault(key, []).append((tag, len(arm["rows"]), vals))

    rows = []
    for key, mem in groups.items():
        if len(mem) < a.minarms:
            continue
        scene = key[2]
        for ax in AXES:
            s = scene_sigma.get((scene, ax)) or SIGMA[ax]
            ses = [MED_FACTOR * s / math.sqrt(n) for _t, n, _v in mem]
            ms = [v[ax] for _t, _n, v in mem]
            ws = [1 / se ** 2 for se in ses]
            mbar = sum(w * m for w, m in zip(ws, ms)) / sum(ws)
            Q = sum((m - mbar) ** 2 / se ** 2 for m, se in zip(ms, ses))
            df = len(mem) - 1
            thr = df + 1.96 * math.sqrt(2 * df)
            spread = max(ms) - min(ms)
            rows.append(dict(scene=scene, ax=ax, Q=Q, df=df, thr=thr, bad=Q > thr, sigma=s,
                             mbar=mbar, spread=spread, arms=len(mem), tags=[t for t, _n, _v in mem]))

    ngroups = len({(r["scene"], r["arms"]) for r in rows}) if rows else 0
    print("连续轴批间一致性（%d 组 × %d 轴 = %d 个检验，每臂 n≥%d）\n"
          % (ngroups, len(AXES), len(rows), a.min))

    print("按轴汇总：")
    print("%-6s %6s %8s %10s %8s" % ("轴", "检验数", "超阈值", "最大 Q", "阈值(最大df)"))
    for ax in AXES:
        rs = [r for r in rows if r["ax"] == ax]
        bad = sum(1 for r in rs if r["bad"])
        worst = max(rs, key=lambda r: r["Q"]) if rs else None
        ax_thr = max(r["thr"] for r in rs) if rs else 0
        print("%-6s %6d %8d %10.2f %10.2f%s"
              % (ax, len(rs), bad, worst["Q"] if worst else 0, ax_thr,
                 "" if bad == 0 else "  ← 有超阈"))

    bad_all = [r for r in rows if r["bad"]]
    print("\n超阈值的组×轴明细（共 %d 条）：" % len(bad_all))
    for r in sorted(bad_all, key=lambda r: -r["Q"]):
        print("  场景%-3s %-4s Q=%6.2f > 阈值%6.2f（df=%d，%d 臂，组内极差 %.2f）"
              % (r["scene"], r["ax"], r["Q"], r["thr"], r["df"], r["arms"], r["spread"]))

    # 多重比较核算
    n = len(rows)
    exp_fp = 0.05 * n
    print("\n多重比较核算：%d 个检验 × α=0.05 ⇒ **期望假阳性 ≈ %.1f**；实测超阈 %d 个 ⇒ %s"
          % (n, exp_fp, len(bad_all),
             "**不高于随机期望**" if len(bad_all) <= exp_fp else "**高于随机期望，需逐条查**"))
    print("⇒ 诚实结论：%s"
          % ("七个连续轴都**未能证明**批间漂移（超阈数不高于假阳性期望）。"
             if len(bad_all) <= exp_fp else
             "有关键轴超阈，跨批比较在这些轴上需加限定。"))
    print("\n限制：中位数的 SE 用正态近似（1.253σ/√n），**σ 取该场景该轴的批内 SD 中位**"
          "（不用全局值——否则方差大的场景会被系统性判为漂移；实测这一处改动就把超阈从 5 条降到 3 条）；"
          "`C3` 是二值为主、未纳入；本检验对 5pp 级漂移无功效。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


