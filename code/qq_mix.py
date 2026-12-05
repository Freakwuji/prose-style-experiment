"""P40：混合池——把 v1/v2 两版按比例合并，能否把 ci 轴调到零点？（`plans/292`）。纯本地。

人类语料本身就是「三位作者的混合」，所以「混合两版生成池」是合法策略。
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
OUT = ROOT / "results" / "qq_mix.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]


def numkey(p: Path) -> int:
    m = re.search(r"c(\d+)\.md$", p.name)
    return int(m.group(1)) if m else 0


def feats(tag: str) -> np.ndarray:
    fs = sorted((POOL / tag).glob("*.md"), key=numkey)
    return np.array([[float(B.feat(p.read_text(encoding="utf-8-sig"))[k]) for k in AX] for p in fs], float)


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    A1 = feats("s1_lean6_200")      # v1
    A2 = feats("s1_lean6_h2_200")   # v2
    print("v1 n=%d | v2 n=%d" % (len(A1), len(A2)))
    out = {"axes": AX, "arms": {}}
    plans = [("v1 单独", A1), ("v2 单独", A2),
             ("混合 50/50", np.vstack([A1[:100], A2[:100]])),
             ("混合 75/25(多 v1)", np.vstack([A1[:150], A2[:50]])),
             ("混合 25/75(多 v2)", np.vstack([A1[:50], A2[:150]]))]
    print("\n%-20s %5s %7s %7s %7s %7s %7s   %7s %7s" % ("池", "n", "|d|", "z_O3c", "z_C", "z_C2", "z_ci", "AUC", "分档"))
    for name, M in plans:
        z = (M.mean(0) - mu) / sd
        l2 = float(np.linalg.norm(z))
        auc = half_auc(M, H, 200)
        grade = "不可检测" if auc < 0.823 else ("可检测" if auc <= 0.87 else "明显可检测")
        out["arms"][name] = {"n": len(M), "l2": l2, "z": z.tolist(), "auc": auc,
                             "grades": grade}
        print("%-20s %5d %7.3f %+7.2f %+7.2f %+7.2f %+7.2f   %7.3f %7s"
              % (name, len(M), l2, z[0], z[4], z[3], z[6], auc, grade))
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
