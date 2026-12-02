# -*- coding: utf-8 -*-
"""登记 r32 / r33 两个臂：_meta.json + _ready.json。只写这两处。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.stdout.reconfigure(encoding="utf-8")

import batch as B  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ARMS = {"samples_r32": "N4c", "samples_r33": "N4c", "samples_r34": "N4c",
        "samples_r36": "N6", "samples_r38": "N6", "samples_r39": "N6-blind",
        "samples_r41": "N6-rule", "samples_r46": "N7",
        "samples_r51": "N7", "samples_r58": "N8",
        "samples_r71": "N9", "samples_r76": "N10"}

for name, arm in ARMS.items():
    P = ROOT / "results" / name
    files = sorted(P.glob("*.md"))
    if not files:
        print(f"  跳过 {name}（无样本）")
        continue
    meta = {}
    for p in files:
        k = int("".join(ch for ch in p.stem if ch.isdigit()) or 0)
        meta[p.stem] = {"arm": arm, "scene": k, "rep": 1}
    (P / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                  encoding="utf-8")
    B.write_ready(P)
    print(f"  {name}: {len(files)} 份，臂 {arm}")
