# -*- coding: utf-8 -*-
"""打印 gate.json v2 的关键字段（只读，不写盘）。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
d = json.loads((ROOT / "results" / "gate.json").read_text(encoding="utf-8"))
print("schema", d["schema_version"], "n_windows", d["n_windows"])
print("H provenance:", json.dumps(d["provenance"]["H"]["per_author"], ensure_ascii=False)[:460])
print()
for k, r in d["compare"].items():
    print(k.ljust(20), f"D={r['ks_D']:.3f}", f"p={r['p_perm']:.3f}",
          str(r.get("cluster_reject_rate")).rjust(6), r["robust"])
print()
print(json.dumps(d["cluster_crosscheck"], ensure_ascii=False, indent=1))
print("诊断", d["diagnostics"])
print("1c", {k: v["overall_reject_pct"] for k, v in d["self_check_1c"].items()})
