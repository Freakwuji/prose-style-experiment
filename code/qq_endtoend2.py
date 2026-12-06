"""**同口径端到端**：机器文档也按 765 字窗口切，与人侧重切窗口完全对齐（`plans/367`）。

`plans/366` 的口径 B 里，人类是 765 字窗口、机器是整篇（约 1100 字）⇒ 长度混入。
本脚本把机器文档用**同一个** `windows()`（同一 W、同一整句对齐规则）切开，
再算 AUC 与作者间 AUC，做真正 apples-to-apples 的比较。

零生成成本。
"""
from __future__ import annotations

import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
from qq_human_band import windows  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

WIN = ROOT / "results" / "qq_human_win_feats.json"
POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qq_endtoend2.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
LEAN6 = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200"]


def machine_windows(tag: str, per_file: int = 4) -> np.ndarray:
    rows = []
    for f in sorted((POOL / tag).glob("*.md")):
        for seg in windows(f.read_text(encoding="utf-8-sig"))[:per_file]:
            ft = B.feat(seg)
            rows.append([ft[k] for k in AX])
    return np.array(rows, float)


def main() -> int:
    d = json.loads(WIN.read_text(encoding="utf-8"))
    byw = {a: np.array(v, float) for a, v in d.items()}
    Hw = np.vstack(list(byw.values()))
    print("人类（765 字窗口）：%s ⇒ %d" % ({a: len(v) for a, v in byw.items()}, len(Hw)))

    print("\n=== 机器侧同规则切窗（每篇最多 4 个）===")
    got, allv = {}, []
    for t in LEAN6:
        M = machine_windows(t)
        a = float(half_auc(Hw, M, 240, seed=777))
        got[t] = a
        allv.append(a)
        print("  %-16s %4d 窗口  AUC %.4f  |d| %.3f" %
              (t, len(M), a, float(np.linalg.norm((M.mean(0) - Hw.mean(0)) / Hw.std(0, ddof=1)))))
    m = float(np.mean(allv))
    print("  均值 %.4f" % m)

    print("\n=== 人类作者间（同口径）===")
    pairs = {}
    for a, b in combinations(byw, 2):
        v = float(half_auc(byw[a], byw[b], 120, seed=71))
        pairs["%s/%s" % (a, b)] = v
        print("  %s/%s %.4f" % (a, b, v))
    lo = min(pairs.values())
    print("\n机器均值 %.4f  vs  最低作者对 %.4f ⇒ %s"
          % (m, lo, "机器落在人类带内（略高于最易分的一对）" if m >= lo else "机器低于最易分的人类对"))
    print("（口径 A 存档 2706 块：机器 0.8087，最低作者对 0.7939 ⇒ 同样是"略高于"）")

    OUT.write_text(json.dumps({"machine": got, "machine_mean": m, "pairs": pairs,
                               "human_windows": len(Hw)}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
