"""复核本线最常引用的锚点数字：**人类作者间可分性 0.822（带 0.762–0.876）**。

做法：用与机器侧完全相同的 7 轴特征与 `half_auc`，在**多个 765 字窗口**（不止每篇第一个）
上重算三个作者两两的 AUC，看能否复现台账里的 0.794 / 0.831 / 0.841。

零生成成本。
"""
from __future__ import annotations

import json
import re
import sys
from itertools import combinations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

OUT = ROOT / "results" / "qq_human_band.json"
SRC = ROOT / "作品"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
CJK = re.compile(r"[\u4e00-\u9fff]")
W = 765
PER_FILE = 120


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def windows(t: str) -> list[str]:
    idx = [m.start() for m in CJK.finditer(t)]
    out, i = [], 0
    while i + W <= len(idx) and len(out) < PER_FILE:
        cut = idx[i + W - 1] + 1
        head = t[:cut]
        k = head.rfind("。")
        seg = head[: k + 1] if k >= int(cut * 0.8) else head
        if len(CJK.findall(seg)) >= int(W * 0.85):
            out.append(seg)
        i += W
    return out


def main() -> int:
    authors = {"何夕": [], "王晋康": [], "韩松": []}
    for p in sorted(SRC.rglob("*.txt")):
        nm = str(p)
        for a in authors:
            if a in nm:
                for seg in windows(read(p)):
                    ft = B.feat(seg)
                    authors[a].append([ft[k] for k in AX])
    for a, v in authors.items():
        print("%-4s %4d 窗口" % (a, len(v)))
    if min(len(v) for v in authors.values()) < 20:
        print("窗口不足，退出")
        return 1

    print("\n=== 作者两两 AUC（half_auc，30 reps）===")
    aucs = {}
    for a, b in combinations(authors, 2):
        A = np.array(authors[a], float)
        Bm = np.array(authors[b], float)
        r = float(half_auc(A, Bm, 30, seed=71))
        aucs["%s/%s" % (a, b)] = r
        print("  %-9s %.4f" % ("%s/%s" % (a, b), r))
    m = float(np.mean(list(aucs.values())))
    lo, hi = float(np.min(list(aucs.values()))), float(np.max(list(aucs.values())))
    print("\n均值 %.4f ／ 范围 %.4f–%.4f" % (m, lo, hi))
    print("台账口径（`plans/267`）：点估计 **0.822**，95% 带 **0.762–0.876**（三对 0.794/0.831/0.841）")
    print("机器参照 lean6+state：**0.8086–0.8090**")
    print("\n判读：机器 AUC 与人类作者间均值差 %+.4f" % (0.8088 - m))
    OUT.write_text(json.dumps({"pairwise": aucs, "mean": m, "min": lo, "max": hi,
                               "n_windows": {k: len(v) for k, v in authors.items()}},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
