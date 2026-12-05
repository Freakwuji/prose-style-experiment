"""通用：给定若干批次 tag，算 |d| 与 200 半拆 AUC（`plans/283` 用）。

用法：python -X utf8 code/qq_arm_eval.py s1_base_n140 s1_charhook_n120 ...
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import band_twoside as B  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
POOL = ROOT / "results" / "pool_n19"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
GRADE = [(0.0, 0.823, "不可检测"), (0.823, 0.87, "可检测"), (0.87, 9.9, "明显可检测")]


def numkey(p: Path) -> int:
    m = re.search(r"c(\d+)\.md$", p.name)
    return int(m.group(1)) if m else 0


def feats(paths):
    rows = []
    for p in paths:
        f = B.feat(p.read_text(encoding="utf-8-sig"))
        rows.append([float(f[k]) for k in AX])
    return np.array(rows, float)


def main(argv: list[str]) -> int:
    tags = argv or ["s1_base_n140"]
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    out = {}
    print("%-22s %5s %8s %8s %8s %10s %9s %8s" % ("臂", "n", "|d|", "AUC", "Δ|d|", "ΔAUC", "95%CI", "分档"))
    base = None
    for tag in tags:
        fs = sorted((POOL / tag).glob("s1c*.md"), key=numkey)
        if not fs:
            print("  跳过（无文件）%s" % tag)
            continue
        M = feats(fs)
        l2 = float(np.linalg.norm((M.mean(0) - mu) / sd))
        a = float(half_auc(H, M))
        g = next(nm for lo, hi, nm in GRADE if lo <= a < hi)
        if tag.startswith("s1_base"):
            base = l2
        out[tag] = {"n": len(fs), "l2": l2, "auc": a, "grade": g}
        print("%-22s %5d %8.3f %8.3f %8s %8s %9s %8s"
              % (tag, len(fs), l2, a, "", "", "", g))
    # 相对基线
    if base is not None:
        print("\n相对空 fill 基线（|d|=%.3f）：" % base)
        for tag, o in out.items():
            if tag.startswith("s1_base"):
                continue
            print("  %-22s Δ|d| %+.3f   ΔAUC %+.3f" % (tag, o["l2"] - base, o["auc"] - 0.905))
    dest = ROOT / "results" / "qq_arm_eval.json"
    old = {}
    if dest.exists():
        try:
            old = json.loads(dest.read_text(encoding="utf-8"))
        except Exception:                              # noqa: BLE001
            old = {}
    old.update(out)
    dest.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已更新 %s" % dest.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
