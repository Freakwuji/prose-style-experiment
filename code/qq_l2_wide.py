"""P10：把 `|d|` 的验证跨度拉开（`plans/261`）。纯本地，0 次生成调用。

`plans/260` 发现 `|d|` 与 AUC 秩相关 ρ=0.714（n=6），但 AUC 跨度只有 0.783–0.827。
本脚本先扫所有场景 1 批次的 `|d|`，再取两端各 2 批测真实 AUC，
看在更宽的跨度上 `|d|` 还对不对。

注意选样偏倚：按 |d| 取极值会使样本的 x 分布被截断，
因此主要判据是「两端排序是否正确」，而不是只看 ρ。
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
SIX = ROOT / "results" / "qq_six_arms.json"
OUT = ROOT / "results" / "qq_l2_wide.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REPS = 200

USED = {"seam2_1", "seam2_1_nosim", "seam2_1_nosim7800",
        "seam2_1_sim12", "seam2_1_tight", "seam2_1_c2fill"}


def scene_of(name: str) -> int | None:
    import re
    m = re.match(r"s(\d)c", name)
    return int(m.group(1)) if m else None


def batch_matrix(tag: str, scene: int | None = None):
    fs = sorted((POOL / tag).glob("*.md"))
    if scene is not None:
        fs = [p for p in fs if p.name.startswith("s%sc" % scene)]
    if len(fs) < 40:
        return None, fs
    rows = []
    for p in fs:
        f = B.feat(p.read_text(encoding="utf-8-sig"))
        rows.append([float(f[k]) for k in AX])
    return np.array(rows, float), fs


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)

    print("扫场景 1 全部批次的 |d| …")
    cands = []
    for p in sorted(POOL.iterdir()):
        if not p.is_dir():
            continue
        tag = p.name
        if tag in USED:
            continue
        # 场景 1 判定：文件名 s1c*，或整批无 sNc 前缀但 mtime 属场景1？保守：只取明确 s1c 的批次
        fs = sorted(p.glob("s1c*.md"))
        if len(fs) < 40:
            continue
        rows = []
        ok = True
        for q in fs[:200]:
            try:
                f = B.feat(q.read_text(encoding="utf-8-sig"))
            except Exception:
                ok = False
                break
            rows.append([float(f[k]) for k in AX])
        if not ok or len(rows) < 40:
            continue
        M = np.array(rows, float)
        cands.append({"tag": tag, "n": len(M), "l2": round(float(np.linalg.norm((M.mean(0) - mu) / sd)), 3)})

    if not cands:
        print("没有找到可用的场景 1 批次（都带 sNc 前缀？）")
        return 1
    cands.sort(key=lambda r: r["l2"])
    print("候选 %d 个，|d| 范围 %.3f – %.3f" % (len(cands), cands[0]["l2"], cands[-1]["l2"]))
    for c in cands[:3] + cands[-3:]:
        print("  %-22s n=%3d |d|=%.3f" % (c["tag"], c["n"], c["l2"]))

    pick = cands[:2] + cands[-2:]
    print("\n测 AUC（%d 批）：" % len(pick))
    six = json.loads(SIX.read_text(encoding="utf-8"))["arms"]
    rows = []
    for c in pick:
        M, _ = batch_matrix(c["tag"], scene=1)
        auc = half_auc_same(H, M, REPS)
        rows.append({**c, "auc": round(auc, 3)})
        print("  %-22s |d|=%.3f  AUC=%.3f" % (c["tag"], c["l2"], auc))

    # 合并已用六批
    for arm, tag in (("baseline", "seam2_1"), ("nosim", "seam2_1_nosim"), ("nosim7800", "seam2_1_nosim7800"),
                     ("sim12", "seam2_1_sim12"), ("tight", "seam2_1_tight"), ("c2fill", "seam2_1_c2fill")):
        fs = sorted((POOL / tag).glob("*.md"))
        M = np.array([[float(B.feat(p.read_text(encoding="utf-8-sig"))[k]) for k in AX] for p in fs], float)
        rows.append({"tag": tag, "n": len(M), "l2": round(float(np.linalg.norm((M.mean(0) - mu) / sd)), 3),
                     "auc": six[arm]["auc_all"]})

    xs = [r["l2"] for r in rows]
    ys = [r["auc"] for r in rows]
    rx = np.argsort(np.argsort(xs)).astype(float)
    ry = np.argsort(np.argsort(ys)).astype(float)
    rho = float((rx - rx.mean()) @ (ry - ry.mean()) / (np.linalg.norm(rx - rx.mean()) * np.linalg.norm(ry - ry.mean())))

    lo = min(rows, key=lambda r: r["l2"])
    hi = max(rows, key=lambda r: r["l2"])
    print("\n合并 %d 批：|d| %.3f–%.3f，AUC %.3f–%.3f，Spearman ρ = %+.3f"
          % (len(rows), min(xs), max(xs), min(ys), max(ys), rho))
    print("最低 |d|：%-20s |d|=%.3f AUC=%.3f" % (lo["tag"], lo["l2"], lo["auc"]))
    print("最高 |d|：%-20s |d|=%.3f AUC=%.3f" % (hi["tag"], hi["l2"], hi["auc"]))
    gap = hi["auc"] - lo["auc"]
    c1 = gap >= 0.03
    c2 = rho >= 0.70
    print("\n判据(plans/261 §三)：C1 两端 AUC 差>=0.03=%s(%.3f) | C2 合并 ρ>=0.70=%s(%+.3f)" % (c1, gap, c2, rho))

    OUT.write_text(json.dumps({"axes": AX, "reps": REPS, "candidates": cands, "rows": rows,
                               "rho": round(rho, 3), "gap_extremes": round(gap, 3),
                               "criteria": {"C1_gap_ok": bool(c1), "C2_rho_ok": bool(c2)},
                               "note": "按|d|取极值会截断x分布，主判据看两端排序"},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
