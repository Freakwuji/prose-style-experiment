"""P4c：删轴审计（`plans/257`）。纯本地，0 次生成调用。

`plans/256` 指认 C（比喻密度）是跨场景方向翻转的主犯。本脚本做留一法：
逐一删掉一根轴，看 cos(偏移向量) 与迁移 AUC 怎么变。

若删任何轴都能改善 ⇒ C 不特殊（撤回 plans/256 §5.4.3）。
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import band_twoside as B  # noqa: E402
from qq_scene_transfer import half_auc_same, projection_auc_same  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qq_c_audit.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REPS = 120


def machine(tag: str):
    fs = sorted((POOL / tag).glob("*.md"))
    rows = []
    for p in fs:
        f = B.feat(p.read_text(encoding="utf-8-sig"))
        rows.append([float(f[k]) for k in AX])
    return np.array(rows, float)


def cosmos(idx: list[int]) -> tuple[float, dict]:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    Hfull7 = np.array([r["x"] for r in d["human"]], float)
    H = Hfull7[:, idx]
    mu_h, sd_h = H.mean(0), H.std(0, ddof=1)
    sd_h[sd_h == 0] = 1.0
    s1 = ((M1[:, idx].mean(0) - mu_h) / sd_h)
    s4 = ((M4a[:, idx].mean(0) - mu_h) / sd_h)
    s4b = ((M4b[:, idx].mean(0) - mu_h) / sd_h)
    c = lambda u, v: float(u @ v / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-12))
    return c(s1, s4), {"cos_s1_s4a": round(c(s1, s4), 3), "H7": Hfull7,
                       "cos_s1_s4b": round(c(s1, s4b), 3),
                       "cos_s4a_s4b": round(c(s4, s4b), 3)}, H


d = json.loads(HUMAN.read_text(encoding="utf-8"))
Hfull = np.array([r["x"] for r in d["human"]], float)
M1 = machine("seam2_1")
M4a = machine("s4_base_ref")
M4b = machine("zero_seam2s4")

rows = []
print("%-12s %8s %8s %8s %9s %9s" % ("特征集", "cos(s1,4a)", "cos(s1,4b)", "cos(4a,4b)", "迁移→4a", "迁移→4b"))
sets = [("全集(7)", list(range(7)))] + [("删 %s" % AX[i], [j for j in range(7) if j != i]) for i in range(7)]
for name, idx in sets:
    c, detail, H = cosmos(idx)
    H7 = detail.pop("H7")
    Hs = H7[:, idx]
    t1 = projection_auc_same(Hs, M4a[:, idx], Hs, M1[:, idx], REPS)
    t2 = projection_auc_same(Hs, M4b[:, idx], Hs, M1[:, idx], REPS)
    rows.append({"set": name, "idx": idx, **detail,
                 "transfer_s4a": round(t1, 3), "transfer_s4b": round(t2, 3)})
    print("%-12s %8.3f %8.3f %8.3f %9.3f %9.3f" % (name, detail["cos_s1_s4a"], detail["cos_s1_s4b"],
                                                   detail["cos_s4a_s4b"], t1, t2))

base = rows[0]
no_c = next(r for r in rows if r["set"] == "删 C")
others = [r for r in rows if r["set"].startswith("删") and r["set"] != "删 C"]

c1 = no_c["cos_s1_s4a"] > 0
c2 = min(no_c["transfer_s4a"], no_c["transfer_s4b"]) >= 0.60
best_gain = max(others, key=lambda r: r["cos_s1_s4a"] - base["cos_s1_s4a"])
c3 = (no_c["cos_s1_s4a"] - base["cos_s1_s4a"]) >= (best_gain["cos_s1_s4a"] - base["cos_s1_s4a"])

print("\n基线：cos %+.3f，迁移 %.3f/%.3f" % (base["cos_s1_s4a"], base["transfer_s4a"], base["transfer_s4b"]))
print("删 C：cos %+.3f，迁移 %.3f/%.3f" % (no_c["cos_s1_s4a"], no_c["transfer_s4a"], no_c["transfer_s4b"]))
print("留一法里 cos 提升最大的（除 C）：%s %+.3f" % (best_gain["set"], best_gain["cos_s1_s4a"]))
print("\n判据(plans/257 §三)：C1 删C后cos>0=%s | C2 删C后迁移>=0.60=%s | C3 删C改善最大=%s" % (c1, c2, c3))

OUT.write_text(json.dumps({"axes": AX, "reps": REPS, "rows": rows,
                           "criteria": {"C1_cos_positive": bool(c1), "C2_transfer_recovers": bool(c2),
                                        "C3_c_is_biggest": bool(c3)}},
                          ensure_ascii=False, indent=1), encoding="utf-8")
print("\n已写 %s" % OUT.name)
