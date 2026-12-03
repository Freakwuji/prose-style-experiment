# -*- coding: utf-8 -*-
"""收工前核对：h7 预演数据是否清干净、h7 实际提交数是不是仍为 0。只读。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from make_board import rows_of

Q = "select count(*) as n from eval_answers where tag = '%s'"
for t in ("h7sim", "h7", "h6"):
    print("%-6s = %s 行" % (t, rows_of(Q % t)[0]["n"]))
