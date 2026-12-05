"""P4：跨场景判别方向迁移（`plans/252`）。纯本地，0 次生成调用。

问题：各批次 AUC 都是「各自拟合方向」算出来的。这个可分性来自
**同一个机器性方向**，还是**每个场景各有一个方向**？

做法：方向固定在场景 1（`seam2_1`）的半拆上拟合，再拿到别的场景检验，
与「同场景拟合」的 AUC 对比。差别只在方向从哪来。
"""
from __future__ import annotations

import json
import re
import statistics as st
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys_path = ROOT / "code"
import sys
sys.path.insert(0, str(sys_path))

import band_twoside as B  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_scene_transfer.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REPS = 200
SEED = 23

TARGETS = [
    ("场景1 seam2_1", "seam2_1", 1),
    ("场景4 s4_base_ref", "s4_base_ref", 4),
    ("场景4 zero_seam2s4", "zero_seam2s4", 4),
]
VS = {"2": "场景2", "3": "场景3", "5": "场景5"}


def rankauc(p, n) -> float:
    a = np.concatenate([p, n])
    r = np.argsort(np.argsort(a)) + 1.0
    rp = r[: len(p)]
    return float((rp.sum() - len(p) * (len(p) + 1) / 2) / (len(p) * len(n)))


def fit_dir(A: np.ndarray, Bv: np.ndarray):
    S = (np.cov(A.T) + np.cov(Bv.T)) / 2 + np.eye(A.shape[1]) * 1e-6
    mu = np.vstack([A, Bv]).mean(0)
    return np.linalg.solve(S, A.mean(0) - Bv.mean(0)), mu


def feats_of(paths, lo=None, hi=None):
    rows = []
    for p in paths:
        f = B.feat(p.read_text(encoding="utf-8-sig"))
        length = float(f["len"])
        if lo is not None and not (lo <= length <= hi):
            continue
        rows.append([float(f[k]) for k in AX])
    return np.array(rows, float) if rows else np.zeros((0, len(AX)))


def load_machine(tag: str):
    fs = sorted((POOL / tag).glob("*.md"))
    return feats_of(fs), feats_of(fs, 600, 900)


def load_human(clean: bool):
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    return np.array([r["x"] for r in d["human"] if (r["clean"] or not clean)], float)


def half_auc_same(A, Bv, reps=REPS):
    """惯用口径：方向在两侧半拆上拟合，另一半检验。"""
    if len(A) < 4 or len(Bv) < 4:
        return float("nan")
    rng = np.random.default_rng(SEED)
    ha, hb = len(A) // 2, len(Bv) // 2
    v = []
    for _ in range(reps):
        i, j = rng.permutation(len(A)), rng.permutation(len(Bv))
        w, mu = fit_dir(A[i[:ha]], Bv[j[:hb]])
        v.append(rankauc((A[i[ha:]] - mu) @ w, (Bv[j[hb:]] - mu) @ w))
    return float(np.mean(v))


def projection_auc_same(A, Bv, srcA, srcB, reps=REPS):
    """迁移：方向只从 src 的半拆拟合；检验仍在 A/Bv 的另一半。"""
    if len(srcA) < 4 or len(srcB) < 4 or len(A) < 4 or len(Bv) < 4:
        return float("nan")
    rng = np.random.default_rng(SEED + 1)
    hs_a, hs_b = len(srcA) // 2, len(srcB) // 2
    ha, hb = len(A) // 2, len(Bv) // 2
    v = []
    for _ in range(reps):
        sa, sb = rng.permutation(len(srcA)), rng.permutation(len(srcB))
        i, j = rng.permutation(len(A)), rng.permutation(len(Bv))
        w, mu = fit_dir(srcA[sa[:hs_a]], srcB[sb[:hs_b]])
        v.append(rankauc((A[i[ha:]] - mu) @ w, (Bv[j[hb:]] - mu) @ w))
    return float(np.mean(v))


def reverse_check(HA: np.ndarray, label: str) -> dict:
    """反向迁移：用场景 4 拟合方向，回测场景 1。

    用途：验证 §5.2 的「符号反转」是不是真的方向相反。
    - 若反向也跌到 0.5 以下 ⇒ 两个场景的机器性方向相反（强证据）
    - 若反向正常（≈同场景）⇒ 是场景 4 独有的分布特性，不是方向相反
    """
    s4_all, s4_cln = load_machine("zero_seam2s4")
    s1_all, s1_cln = load_machine("seam2_1")
    S4 = s4_cln if "干净" in label else s4_all
    S1 = s1_cln if "干净" in label else s1_all
    if len(S4) < 12 or len(S1) < 12:
        return {}
    same = half_auc_same(HA, S1)
    trans = projection_auc_same(HA, S1, HA, S4)
    print("\n反向迁移（源=场景4 zero_seam2s4 %d 份 → 目标=场景1 %d 份）" % (len(S4), len(S1)))
    print("  同场景 AUC %.3f | 反向迁移 AUC %.3f | 差 %+.3f" % (same, trans, trans - same))
    if trans < 0.5:
        print("  ⇒ 反向迁移也低于 0.5 ⇒ **两个场景的机器性方向确实相反**")
    elif trans >= same - 0.15:
        print("  ⇒ 反向迁移基本正常 ⇒ 不是方向相反，而是场景 4 独有的分布特性")
    else:
        print("  ⇒ 反向迁移部分下降 ⇒ 方向部分不同，符号反转的说法要收敛")
    return {"same_scene1": round(same, 3), "reverse_transfer": round(trans, 3),
            "delta": round(trans - same, 3)}


def main() -> int:
    res = {}
    for clean in (False, True):
        label = "干净稿" if clean else "全量"
        HA = load_human(clean)
        # 源：场景 1
        src_all, src_cln = load_machine("seam2_1")
        SRC_M = src_cln if clean else src_all
        print("\n=== %s 口径：人类 %d 块，源批次(场景1) %d 份 ===" % (label, len(HA), len(SRC_M)))
        rows = []
        print("%-22s %6s %10s %10s %8s" % ("目标", "n", "同场景AUC", "迁移AUC", "差"))
        for name, tag, sc in TARGETS:
            mall, mcln = load_machine(tag)
            M = mcln if clean else mall
            if len(M) < 12:
                continue
            same = half_auc_same(HA, M)
            trans = projection_auc_same(HA, M, HA, SRC_M)
            print("%-22s %6d %10.3f %10.3f %+8.3f" % (name, len(M), same, trans, trans - same))
            rows.append({"target": name, "tag": tag, "scene": sc, "n": len(M),
                         "same": round(same, 3), "transfer": round(trans, 3),
                         "delta": round(trans - same, 3)})
        # v_seam2 的三场景（文件名 s{scene}c..）
        for sc, scname in VS.items():
            for name, lo, hi in ((scname, None, None), (scname + "(长度门)", 600, 900)):
                fs = sorted((POOL / "v_seam2").glob("s%sc*.md" % sc))
                M = feats_of(fs, lo, hi)
                if len(M) < 12:
                    continue
                same = half_auc_same(HA, M)
                trans = projection_auc_same(HA, M, HA, SRC_M)
                print("%-22s %6d %10.3f %10.3f %+8.3f" % (name, len(M), same, trans, trans - same))
                rows.append({"target": name, "tag": "v_seam2", "scene": int(sc), "n": len(M),
                             "same": round(same, 3), "transfer": round(trans, 3),
                             "delta": round(trans - same, 3)})
        res[label] = rows
        res[label + "_reverse"] = reverse_check(HA, label)

        # 判据
        selfrow = next((r for r in rows if r["tag"] == "seam2_1"), None)
        c1 = bool(selfrow and selfrow["transfer"] >= 0.80)
        c2 = all(r["transfer"] >= r["same"] - 0.05 for r in rows)
        c2p = any(r["transfer"] < r["same"] - 0.15 for r in rows)
        print("\n判据(plans/252 §三)：C1 自迁移>=0.80=%s(%s) | C2 全部迁移>=同场景-0.05=%s | C2' 存在<-0.15=%s"
              % (c1, selfrow["transfer"] if selfrow else "n/a", c2, c2p))
        res[label + "_criteria"] = {"C1_self_ok": c1, "C2_transfer_ok": c2, "C2p_scene_specific": c2p}

    OUT.write_text(json.dumps({"axes": AX, "reps": REPS, "seed": SEED, "source": "seam2_1 (scene 1)",
                               "results": res}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
