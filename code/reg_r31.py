# -*- coding: utf-8 -*-
"""r31 N4L 登记：_meta.json + _ready.json。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.stdout.reconfigure(encoding="utf-8")

import batch as B  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
P = ROOT / "results" / "samples_r31"
meta = {}
for p in sorted(P.glob("*.md")):
    k = int("".join(ch for ch in p.stem if ch.isdigit()) or 0)
    meta[p.stem] = {"arm": "N4L", "scene": k, "rep": 1}
(P / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
B.write_ready(P)
print(f"_meta.json {len(meta)} 条；样本 {len(list(P.glob('*.md')))} 份 → {P}")
