# -*- coding: utf-8 -*-
"""给 prompts_r26 生成 _meta.json（run_batch 登记 sha256 时需要臂名）。

臂名取 N4（= r25 之后新增的第四段约束臂），scene 用 s{k} 对应的场景序号。
"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
root = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(root / "code"))

out = root / "results" / "prompts_r26" / "_meta.json"
meta = {}
for k in range(1, 13):
    meta[f"s{k}n4"] = {"arm": "N4", "scene": str(k), "rep": 1}
out.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("写出", out, len(meta), "条")
