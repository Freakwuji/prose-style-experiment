# -*- coding: utf-8 -*-
"""核查：干净稿 46.7% 到底是"错的"还是"真有一条臂"（零调用）。

背景：2026-12-06 10:08 我把「干净稿最佳 46.7%」判为错、改成 41.0%（记在 `plans/267` §零补）。
但 `code/qa_config_best.py --min 60` 又报出单臂最高 **46.7%（n=120）**。
二者必有一错。本脚本按同一份导出 JSON，列出干净稿率最高的若干臂（带 tag、k/n、CI），
再与 `qa_strict_rank.py` 的 min=100 口径对照，看差异是否来自 `--min`。
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

FIELDS = ["len", "Bc", "C", "C2", "C3", "O3", "O3c", "S1", "ci"]
H_O3C = 55.9
LO, HI = 0.7 * H_O3C, 1.4 * H_O3C


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return 100 * (c - h) / d, 100 * (c + h) / d


def main():
    doc = json.loads((ROOT / "results" / "qa_arm_features.json").read_text(encoding="utf-8"))
    rows = []
    for tag, arm in doc["arms"].items():
        m = arm.get("meta") or {}
        n = len(arm["rows"])
        g = c = s = 0
        for r in arm["rows"]:
            d = dict(zip(FIELDS, r))
            if 600 <= d["len"] <= 900:
                g += 1
                if d["C3"] == 0:
                    c += 1
                    if LO <= d["O3c"] <= HI:
                        s += 1
        rows.append(dict(tag=tag, n=n, g=g, c=c, s=s, scene=m.get("scene_file"),
                         clean=100 * c / n if n else 0))
    rows.sort(key=lambda r: -r["clean"])
    print("干净稿率最高的 12 条臂（不分 n）")
    print("%-26s %-3s %5s %6s %8s %-16s" % ("tag", "场景", "n", "k", "干净%", "95%CI"))
    for r in rows[:12]:
        lo, hi = wilson(r["c"], r["n"])
        tag = r["tag"] + ("  ←含v1/v2" if re.search(r"v1|v2", r["tag"]) else "")
        print("%-26s %-3s %5d %6d %7.1f%% [%5.1f,%5.1f]"
              % (tag, r["scene"], r["n"], r["c"], r["clean"], lo, hi))

    print("\n同一问题在 min=100 口径下（qa_strict_rank.py 默认）：")
    big = [r for r in rows if r["n"] >= 100]
    big.sort(key=lambda r: -r["clean"])
    for r in big[:5]:
        print("  %-26s n=%3d 干净 %5.1f%%（%d/%d）" % (r["tag"], r["n"], r["clean"], r["c"], r["n"]))

    print("\nmin=100 时的最高干净稿率：%.1f%%（%s）" % (big[0]["clean"], big[0]["tag"]))
    print("min=60  时的最高干净稿率：%.1f%%（%s）" % (rows[0]["clean"], rows[0]["tag"]))
    print("\n⇒ 若两者相同，则 46.7%% 与 41.0%% 的差异不是 --min 造成的，需要另找原因。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
