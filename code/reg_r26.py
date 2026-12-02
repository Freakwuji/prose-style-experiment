# -*- coding: utf-8 -*-
"""r26 登记：把 samples_r26 现有 .md 写进 _ready.json，并按 s{k}n4 补 _meta.json。

用法：python code/reg_r26.py            # 自动扫现有文件
      python code/reg_r26.py --batch    # 扫完再跑 run_batch 出 Delta
"""
import json
import re
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))
from batch import write_ready  # noqa: E402

D = ROOT / "results" / "samples_r26"
print(write_ready(D))
mp = D / "_meta.json"
meta = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
for f in sorted(D.glob("*.md")):
    m = re.match(r"s(\d+)n(\d+)$", f.stem)
    if not m:
        print("跳过（名字不符 sNNnM）:", f.name)
        continue
    stem = f.stem
    if stem not in meta:
        meta[stem] = {"arm": "N4", "scene": m.group(1), "rep": 1}
mp.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"_meta.json 共 {len(meta)} 条；样本 {len(list(D.glob('*.md')))} 份")
if "--batch" in sys.argv:
    n = len(list(D.glob("*.md")))
    subprocess.run([sys.executable, str(ROOT / "code" / "run_batch.py"), "samples_r26",
                    f"r26 N4 扩容 s1-s{n}"], cwd=str(ROOT))
