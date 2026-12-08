"""主效应臂（lean6 → nosim）的干预特异性：七轴变化。

表 4 原本只给了 P161/P162/P163 三臂，**独缺主效应臂本身**——而主效应是全篇标题级主张。
本脚本用与 `qq_arm_eval.py` 相同的特征函数，在池文档上算两条件的七轴均值与差，
写成 `results/mainarm_axes.json`，供 `qq_paper_tables.py` 的表 4 直读（禁手抄）。

用法：python -X utf8 code/qq_mainarm_axes.py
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

POOL = ROOT / "results" / "pool_n19"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
PAIRS = [("A", "p140_L6c", "p128_C"), ("B", "p140_L6a", "p138_Cn"),
         ("C", "p140_L6b", "p139_Cn"), ("D", "p141_L6d", "p141_Nd"),
         ("E", "p142_L6e", "p142_Ne"), ("F", "p142_L6f", "p142_Nf")]
NITEM = 20


def numkey(p: Path) -> int:
    m = re.search(r"c(\d+)\.md$", p.name)
    return int(m.group(1)) if m else 0


def arm_feats(tag: str, limit: int = NITEM) -> np.ndarray:
    fs = sorted((POOL / tag).glob("s1c*.md"), key=numkey)[:limit]
    rows = []
    for p in fs:
        f = B.feat(p.read_text(encoding="utf-8-sig"))
        rows.append([float(f[k]) for k in AX])
    return np.array(rows, float)


def main() -> int:
    per = {}
    for name, lt, nt in PAIRS:
        a, b = arm_feats(lt), arm_feats(nt)
        if not len(a) or not len(b):
            print("!! %s 缺文档：lean6 %d / nosim %d" % (name, len(a), len(b)))
            return 1
        per[name] = {"lean6": a.mean(0).tolist(), "nosim": b.mean(0).tolist(),
                     "n_lean6": len(a), "n_nosim": len(b)}

    # 逐对先算差，再对 6 对取均值（与表 4 其它臂同口径：都是"处理 − 对照"的平均）
    d = {}
    for i, k in enumerate(AX):
        d[k] = float(np.mean([per[p]["nosim"][i] - per[p]["lean6"][i] for p in per]))
    c_lean = float(np.mean([per[p]["lean6"][AX.index("C")] for p in per]))
    c_nosim = float(np.mean([per[p]["nosim"][AX.index("C")] for p in per]))

    # 共同标尺：lean6 臂的**组内（逐篇）SD**。四臂都以柜内文本为起点，
    # 用同一把尺子才能比较"哪个轴动得更多"——原始单位不同量纲，不能直接排行。
    sd_lean = {}
    for i, k in enumerate(AX):
        vals = []
        for name, lt, _ in PAIRS:
            a = arm_feats(lt)
            vals.extend(a[:, i].tolist())
        sd_lean[k] = float(np.std(vals, ddof=1))

    out = {"arm": "lean6→nosim（禁比喻）", "axes_delta": {k: round(v, 4) for k, v in d.items()},
           "sd_lean6": {k: round(v, 4) for k, v in sd_lean.items()},
           "delta_over_sd": {k: round(d[k] / sd_lean[k], 4) if sd_lean[k] else None for k in AX},
           "C_before": round(c_lean, 4), "C_after": round(c_nosim, 4),
           "n_item_per_cond": NITEM, "n_pairs": len(per),
           "per_pair": {p: {"lean6": [round(x, 4) for x in per[p]["lean6"]],
                            "nosim": [round(x, 4) for x in per[p]["nosim"]]} for p in per},
           "note": "轴顺序 %s；与表 4 其它臂同口径（逐对差再平均）。"
                   "sd_lean6 = lean6 臂 120 篇的逐篇 SD（共同标尺）。" % ",".join(AX)}
    (ROOT / "results" / "mainarm_axes.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print("主效应臂 lean6→nosim（%d 对 × %d 篇）" % (len(per), NITEM))
    print("  %-4s %10s %10s %10s" % ("轴", "Δ原始", "lean6 SD", "Δ/SD"))
    for k in AX:
        print("  %-4s %+10.3f %10.3f %+10.2f" % (k, d[k], sd_lean[k], d[k] / sd_lean[k] if sd_lean[k] else 0))
    print("  C 均值 %.3f → %.3f" % (c_lean, c_nosim))
    print("已写 results/mainarm_axes.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
