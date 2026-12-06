"""P86 机制分析（零生成）：**"显式比喻标记"还是"比喻密度"在预测机器性？**

依据 `plans/341` 与 `results/qq_p84b.json` 的事后观察：
- `p84b_only3`：显式比喻被压到 0.119/千字，但 `C_z` 只 −0.08（宽口径比喻密度仍接近人类），
  AUC **0.7912（全项目最低）**；
- `p82_nocmp`：显式比喻 0.039/千字，`C_z` **−0.58**（宽口径也被压过头），AUC **0.8604（变差）**。

⇒ 假设：**"显式比喻标记"（像…一样/仿佛/宛如）才是机器特征；比喻修辞本身不是。**

做法：对每个已有批，算三样东西，看谁与 AUC 相关：
1. `explicit` = 显式标记/千字（regex）；
2. `C_z` = 宽口径比喻轴（band_twoside 的 `C`）标准化值；
3. `AUC` = half_auc。
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_p86.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
CJK = re.compile(r"[\u4e00-\u9fff]")
EXPL = re.compile(r"仿佛|宛如|犹如|好似|如同|[像似][^。！？]{0,14}(一般|一样|似的)")
TAGS = [
    "s1_base_n140", "p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200",
    "p70_state_200", "p68_state_200", "p68_conn1_200", "p63_8k_200",
    "p82_nocmp_200", "p84_cal_200", "p84b_only3_200",
    "p76_qwen_200", "p76_qwen_base_100", "p76_q27b_probe",
]


def spearman(a: list[float], b: list[float]) -> float:
    ra = np.argsort(np.argsort(a)).astype(float)
    rb = np.argsort(np.argsort(b)).astype(float)
    return float(np.corrcoef(ra, rb)[0, 1])


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.vstack([np.array(v, float) for v in byw.values()])
    mu, sd = H.mean(0), H.std(0, ddof=1)
    iC = AX.index("C")

    rows = []
    for tag in TAGS:
        files = sorted((POOL / tag).glob("*.md"))
        if len(files) < 30:
            print("%-18s 跳过（%d 份）" % (tag, len(files)))
            continue
        cjk = expl = 0
        F = []
        for f in files:
            t = f.read_text(encoding="utf-8-sig")
            cjk += len(CJK.findall(t))
            expl += len(EXPL.findall(t))
            ft = B.feat(t)
            F.append([ft[a] for a in AX])
        M = np.array(F, float)
        z = (M.mean(0) - mu) / sd
        r = dict(tag=tag, n=len(files), expl=1000.0 * expl / max(cjk, 1),
                 Cz=float(z[iC]), l2=float(np.linalg.norm(z)),
                 auc=float(half_auc(H, M, 25, seed=41)))
        rows.append(r)
        print("%-18s n=%3d 显式%5.3f/千字  C_z=%+.2f  |d|=%.3f  AUC=%.4f"
              % (r["tag"], r["n"], r["expl"], r["Cz"], r["l2"], r["auc"]))

    a = [r["auc"] for r in rows]
    print("\n=== 谁在预测 AUC（Spearman，n=%d 批）===" % len(rows))
    for k, nm in (("expl", "显式比喻/千字"), ("Cz", "C_z 宽口径"), ("l2", "|d|")):
        v = [r[k] for r in rows]
        print("  %-14s ρ = %+.3f" % (nm, spearman(v, a)))

    cz = [abs(r["Cz"]) for r in rows]
    print("  %-14s ρ = %+.3f" % ("|C_z| 偏离 0", spearman(cz, a)))
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
