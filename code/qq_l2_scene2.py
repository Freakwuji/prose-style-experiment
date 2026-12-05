"""P13：`|d|` 校准能否跨场景（场景 2，`plans/264`）。纯本地，0 次生成调用。

先扫场景 2 全部批次 |d|，按分层取 6 批，跑标准自拟合 AUC，检查秩相关。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import band_twoside as B  # noqa: E402
from qq_scene_transfer import half_auc_same  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qq_l2_scene2.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REPS = 200
SCAN = 70


def mat(tag: str, scene: int, limit: int | None = None) -> np.ndarray:
    fs = sorted((POOL / tag).glob("s%dc*.md" % scene))
    if limit:
        fs = fs[:limit]
    rows = []
    for p in fs:
        f = B.feat(p.read_text(encoding="utf-8-sig"))
        rows.append([float(f[k]) for k in AX])
    return np.array(rows, float)


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)

    cands = []
    for p in sorted(POOL.iterdir()):
        if not p.is_dir():
            continue
        fs = sorted(p.glob("s2c*.md"))
        if len(fs) < 40:
            continue
        M = mat(p.name, 2, SCAN)
        cands.append((p.name, len(fs), float(np.linalg.norm((M.mean(0) - mu) / sd))))
    cands.sort(key=lambda r: r[2])
    print("场景2 候选 %d 批，|d| %.3f–%.3f" % (len(cands), cands[0][2], cands[-1][2]))

    # 分层：两端各2 + 中部2（按序号 1/3 与 2/3 处）
    n = len(cands)
    pick_i = [0, 1, n // 3, (2 * n) // 3, n - 2, n - 1]
    pick = [cands[i] for i in dict.fromkeys(pick_i)]
    print("\n取样 6 批：")
    for t, k, l in pick:
        print("  %-22s n=%3d |d|=%.3f" % (t, k, l))

    rows = []
    print("\n测 AUC：")
    for t, k, l in pick:
        M = mat(t, 2)
        auc = half_auc_same(H, M, REPS)
        rows.append({"tag": t, "n": len(M), "l2": round(l, 3), "auc": round(auc, 3)})
        print("  %-22s |d|=%.3f  AUC=%.3f" % (t, l, auc))

    xs = [r["l2"] for r in rows]
    ys = [r["auc"] for r in rows]
    rx = np.argsort(np.argsort(xs)).astype(float)
    ry = np.argsort(np.argsort(ys)).astype(float)
    rx -= rx.mean()
    ry -= ry.mean()
    rho = float(rx @ ry / (np.linalg.norm(rx) * np.linalg.norm(ry) + 1e-12))

    lo = min(rows, key=lambda r: r["l2"])
    hi = max(rows, key=lambda r: r["l2"])
    gap = hi["auc"] - lo["auc"]
    c1 = rho >= 0.70
    c2 = gap >= 0.05
    # C3：与场景1同 |d| 水平的对比（场景1 校准表插值）
    s1 = [(1.448, 0.870), (1.627, 0.885), (1.861, 0.930), (1.926, 0.897), (0.727, 0.667),
          (0.937, 0.783), (1.076, 0.822), (1.127, 0.827)]
    c3 = None
    print("\n场景2 Spearman ρ = %+.3f（n=%d）" % (rho, len(rows)))
    print("两端：最低 |d| %s %.3f→%.3f ；最高 |d| %s %.3f→%.3f ；差 %+.3f"
          % (lo["tag"], lo["l2"], lo["auc"], hi["tag"], hi["l2"], hi["auc"], gap))
    print("\n判据(plans/264 §三)：C1 ρ>=0.70=%s | C2 两端差>=0.05=%s(%.3f)" % (c1, c2, gap))
    if not c1:
        print("  ⇒ |d| 退回「场景 1 专用」，须在 plans/231 §十一 写明限定。")
    else:
        print("  ⇒ 校准跨场景成立，|d| 可作通用工具。")

    OUT.write_text(json.dumps({"scene": 2, "candidates": [{"tag": t, "n": k, "l2": round(l, 3)}
                                                          for t, k, l in cands],
                               "picked": rows, "rho": round(rho, 3), "gap": round(gap, 3),
                               "criteria": {"C1_rho_ok": bool(c1), "C2_gap_ok": bool(c2)}},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
