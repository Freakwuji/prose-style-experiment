# -*- coding: utf-8 -*-
"""诚实排行榜：**按配置**（≥2 臂合并）而不是按单臂排名（零调用）。

动机（`plans/350`/`353`）：本线三个"最高值"全部是单臂/单批极值——
严格档 25.0%（max-of-6）、截断后 29.2%（单臂 n=120）、干净稿 41.0%（单臂）。
臂间差异本来就多是抽样噪声（`plans/351`：40 个检验仅 1 处勉强越阈），
所以"哪条臂最好"这个问题本身是错的；该问"哪个配置最好"，且该配置至少 2 臂。

本脚本对三个端点（长度门 / 干净稿 / 严格）各出一张表：
  · 单臂最高（含 n 与 Wilson CI）——作对照，标出它的臂数
  · 配置合并最高（≥`--minarms` 臂，Wilson CI，附组内极差）
  · 两者之差，以及"单臂最高是否落在合并 CI 内"

用法：python -X utf8 code/qa_config_best.py --min 60 --minarms 2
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
HUMAN = dict(gate=None, clean=76.7, strict=42.6)
FIELDS = ["len", "Bc", "C", "C2", "C3", "O3", "O3c", "S1", "ci"]


def wilson(k: int, n: int, z: float = 1.96):
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d


def counts(rows):
    g = c = s = 0
    for r in rows:
        d = dict(zip(FIELDS, r))
        if 600 <= d["len"] <= 900:
            g += 1
            if d["C3"] == 0:
                c += 1
                if LO <= d["O3c"] <= HI:
                    s += 1
    return g, c, s, len(rows)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, default=60, help="单臂最少篇数")
    ap.add_argument("--minarms", type=int, default=2, help="合并组最少臂数")
    a = ap.parse_args()

    doc = json.loads((ROOT / "results" / "qa_arm_features.json").read_text(encoding="utf-8"))
    arms = {}                      # tag -> (n, gate, clean, strict, meta)
    groups: dict[tuple, list] = {}
    for tag, arm in doc["arms"].items():
        m = arm.get("meta") or {}
        if len(arm["rows"]) < a.min:
            continue
        if re.search(r"v1|v2", tag):        # head 变体（meta 不记 head）
            continue
        g, c, s, n = counts(arm["rows"])
        arms[tag] = dict(n=n, gate=g, clean=c, strict=s, meta=m)
        groups.setdefault((m.get("fill"), m.get("skel"), m.get("scene_file")), []).append(tag)

    def label(tag):
        m = arms[tag]["meta"]
        fill = (m.get("fill") or "")
        parts = [p for p in fill.split(",") if p.strip()]
        base = {"charhook", "nobare", "nb2", "holdobj", "zeroana", "lema3", "seam2", "dense"}
        extras = [p for p in parts if p not in base]
        short = ("E" if "dense" in parts else "去dense") + ("+" + "+".join(extras) if extras else "")
        return "场景%s %s %s" % (m.get("scene_file"), m.get("skel"), short)

    for key, human in (("gate", None), ("clean", HUMAN["clean"]), ("strict", HUMAN["strict"])):
        print("\n" + "=" * 78)
        print("端点：%s%s" % ({"gate": "长度门", "clean": "干净稿", "strict": "严格三档"}[key],
                           "" if human is None else "（人类 %.1f%%）" % human))
        print("=" * 78)

        # 单臂最高
        best1 = max(arms.items(), key=lambda kv: kv[1][key] / kv[1]["n"])
        tag1, d1 = best1
        p1 = d1[key] / d1["n"]
        lo1, hi1 = wilson(d1[key], d1["n"])
        print("  单臂最高：%-28s %5.1f%%（n=%d，CI[%.1f,%.1f]）"
              % (label(tag1), 100 * p1, d1["n"], 100 * lo1, 100 * hi1))

        # 配置合并
        rows = []
        for gkey, tags in groups.items():
            if len(tags) < a.minarms:
                continue
            K = sum(arms[t][key] for t in tags)
            N = sum(arms[t]["n"] for t in tags)
            if N == 0:
                continue
            lo, hi = wilson(K, N)
            rates = [100 * arms[t][key] / arms[t]["n"] for t in tags]
            rows.append(dict(label=label(tags[0]), tags=sorted(tags), K=K, N=N,
                             p=100 * K / N, lo=100 * lo, hi=100 * hi,
                             rng=max(rates) - min(rates)))
        rows.sort(key=lambda r: -r["p"])
        if not rows:
            print("  没有满足 ≥%d 臂的配置组。" % a.minarms)
            continue
        print("  配置合并最高（≥%d 臂）：" % a.minarms)
        for r in rows[:5]:
            extra = "" if human is None else "　= 人类的 %3.0f%%" % (100 * r["p"] / human)
            print("    %-28s %5.1f%%（%d 臂 %d 篇，CI[%.1f,%.1f]，组内极差 %4.1fpp）%s"
                  % (r["label"], r["p"], len(r["tags"]), r["N"], r["lo"], r["hi"], r["rng"], extra))
            print("      └ %s" % "、".join(r["tags"][:6]) + ("…" if len(r["tags"]) > 6 else ""))

        top = rows[0]
        inside = top["lo"] <= 100 * p1 <= top["hi"]
        print("  差值：单臂最高 − 合并最高 = %+.1fpp；单臂最高%s落在合并最高 CI 内 ⇒ %s"
              % (100 * p1 - top["p"], "" if inside else "**不**",
                 "两者不矛盾，单臂只是精度差" if inside else "单臂显著高于任何有重复支持的配置"))

    print("\n" + "=" * 78)
    print("规则：报「哪个配置最好」并注明臂数；单臂最高只能作对照，且必须写 n 与 CI。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
