"""P30 辅助：逐键三臂的 200 次半拆 AUC（`plans/282`）。

|d| 只用于排序，过线判断要 AUC。复用 band_twoside 特征 + qq_author_auc.half_auc。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import band_twoside as B  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

OUT = ROOT / "results" / "qq_key_single_auc.json"
HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
POOL = ROOT / "results" / "pool_n19"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
TAGS = ["s1_base_n140", "s1_dense_n140", "s1_seam2_n140", "seam2_1"]


def numkey(p: Path) -> int:
    import re
    m = re.search(r"c(\d+)\.md$", p.name)
    return int(m.group(1)) if m else 0


def feats(paths) -> np.ndarray:
    rows = []
    for p in paths:
        f = B.feat(p.read_text(encoding="utf-8-sig"))
        rows.append([float(f[k]) for k in AX])
    return np.array(rows, float)


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    print("人类 %d 块" % len(H))
    out = {}
    for tag in TAGS:
        fs = sorted((POOL / tag).glob("*.md"), key=numkey)
        if not fs:
            print("  跳过（无文件）%s" % tag)
            continue
        M = feats(fs)
        l2 = float(np.linalg.norm((M.mean(0) - mu) / sd))
        a = half_auc(H, M)
        out[tag] = {"n": len(fs), "l2": l2, "auc": float(a)}
        print("  %-16s n=%-4d |d|=%.3f  AUC=%.3f" % (tag, len(fs), l2, a))
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    print("分档：<0.823 不可检测 / 0.823-0.87 可检测 / >0.87 明显可检测")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
