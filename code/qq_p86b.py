"""P86b：把 qwen/q27b 三批去掉，**只在 deepseek 批内**再看相关，避免跨模型放大。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
rows = json.loads((ROOT / "results" / "qq_p86.json").read_text(encoding="utf-8"))
CROSS = {"p76_qwen_200", "p76_qwen_base_100", "p76_q27b_probe"}
DS = [r for r in rows if r["tag"] not in CROSS]


def spear(a, b):
    ra = np.argsort(np.argsort(a)).astype(float)
    rb = np.argsort(np.argsort(b)).astype(float)
    return float(np.corrcoef(ra, rb)[0, 1])


print("=== deepseek 批内（n=%d）===" % len(DS))
a = [r["auc"] for r in DS]
for k, nm in (("expl", "显式比喻/千字"), ("Cz", "C_z 有符号"),
              ("l2", "|d|")):
    print("  %-14s ρ = %+.3f" % (nm, spear([r[k] for r in DS], a)))
print("  %-14s ρ = %+.3f" % ("|C_z|", spear([abs(r["Cz"]) for r in DS], a)))

print("\n按 |C_z| 排序：")
for r in sorted(DS, key=lambda r: abs(r["Cz"])):
    print("  |C_z|=%+.2f  C_z=%+.2f  |d|=%.3f  AUC=%.4f  显式%.3f  %s"
          % (abs(r["Cz"]), r["Cz"], r["l2"], r["auc"], r["expl"], r["tag"]))
