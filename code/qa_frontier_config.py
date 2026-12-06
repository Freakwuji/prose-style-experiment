# -*- coding: utf-8 -*-
"""拒绝采样前沿的**配置合并版**：用合并 p 而不是单臂最高 p（零调用）。

动机：`plans/349` 的「一件严格合格稿 = **5.85 次生成**」用的是**单臂最高**率（`a_p27_s3_base` 25.0%，n=100）。
按 `plans/350`/`353`/`354` 的三次教训，单臂最高系统性高于该配置真实水平 3.9–10.3pp，
所以 5.85 是**乐观**的。本脚本按配置（fill+skel+场景，≥`--minarms` 臂）合并 p 再算前沿：
  F(k) = 1 − (1 − p)^k；真实成本 = k / F(k) 次生成 / 件
并同时给出"合并前（单臂最高）"作对照，量化乐观幅度。

用法：python -X utf8 code/qa_frontier_config.py --min 60 --minarms 2 --k 4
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

H_O3C = 55.9
LO, HI = 0.7 * H_O3C, 1.4 * H_O3C
FIELDS = ["len", "Bc", "C", "C2", "C3", "O3", "O3c", "S1", "ci"]
BASE = {"charhook", "nobare", "nb2", "holdobj", "zeroana", "lema3", "seam2", "dense"}


def label(meta):
    parts = [p for p in (meta.get("fill") or "").split(",") if p.strip()]
    extras = [p for p in parts if p not in BASE]
    return "场景%s %s %s" % (meta.get("scene_file"), meta.get("skel"),
                             ("E" if "dense" in parts else "去dense")
                             + ("+" + "+".join(extras) if extras else ""))


def counts(rows):
    s = 0
    for r in rows:
        d = dict(zip(FIELDS, r))
        if 600 <= d["len"] <= 900 and d["C3"] == 0 and LO <= d["O3c"] <= HI:
            s += 1
    return s, len(rows)


def cost(p, k):
    if p <= 0:
        return float("inf")
    return k / (1 - (1 - p) ** k)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, default=60)
    ap.add_argument("--minarms", type=int, default=2)
    ap.add_argument("--k", type=int, default=4)
    a = ap.parse_args()

    doc = json.loads((ROOT / "results" / "qa_arm_features.json").read_text(encoding="utf-8"))
    arms, groups = {}, {}
    for tag, arm in doc["arms"].items():
        m = arm.get("meta") or {}
        if len(arm["rows"]) < a.min or re.search(r"v1|v2", tag):
            continue
        s, n = counts(arm["rows"])
        arms[tag] = dict(s=s, n=n, p=s / n, meta=m)
        groups.setdefault((m.get("fill"), m.get("skel"), m.get("scene_file")), []).append(tag)

    k = a.k
    print("拒绝采样前沿：配置合并 p vs 单臂最高 p（k=%d，F(k)=1−(1−p)^k，成本=k/F）\n" % k)

    # 单臂最高（作对照）
    best = max(arms.items(), key=lambda kv: kv[1]["p"])
    print("单臂最高：%-28s p=%.1f%%（n=%d）⇒ F=%d%%  成本 %.2f 次/件"
          % (label(best[1]["meta"]), 100 * best[1]["p"], best[1]["n"],
             100 * (1 - (1 - best[1]["p"]) ** k), cost(best[1]["p"], k)))

    rows = []
    for gkey, tags in groups.items():
        if len(tags) < a.minarms:
            continue
        K = sum(arms[t]["s"] for t in tags)
        N = sum(arms[t]["n"] for t in tags)
        if N == 0:
            continue
        p = K / N
        rows.append(dict(label=label(arms[tags[0]]["meta"]), tags=sorted(tags),
                         K=K, N=N, p=p, F=1 - (1 - p) ** k, c=cost(p, k)))
    rows.sort(key=lambda r: r["c"])
    print("\n配置合并（≥%d 臂）按成本从低到高：" % a.minarms)
    print("%-28s %4s %5s %7s %7s %7s %8s" % ("配置", "臂", "篇", "p", "F(4)", "成本", "组内p极差"))
    for r in rows[:10]:
        ps = [arms[t]["p"] for t in r["tags"]]
        print("%-28s %4d %5d %6.1f%% %6.1f%% %6.2f 次 %7.1fpp"
              % (r["label"], len(r["tags"]), r["N"], 100 * r["p"], 100 * r["F"], r["c"],
                 100 * (max(ps) - min(ps))))
    if rows:
        print("\n最优配置 %.2f 次/件（%s，%d 臂 %d 篇）"
              % (rows[0]["c"], rows[0]["label"], len(rows[0]["tags"]), rows[0]["N"]))
        print("对照：单臂最高 %.2f 次/件 ⇒ **乐观了 %.2f 次/件（%.0f%%）**"
              % (cost(best[1]["p"], k), cost(best[1]["p"], k) - rows[0]["c"],
                 100 * (cost(best[1]["p"], k) / rows[0]["c"] - 1)))
        med = sorted(r["c"] for r in rows)
        print("全部配置成本中位 %.2f 次/件（共 %d 个配置）" % (med[len(med) // 2], len(rows)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
