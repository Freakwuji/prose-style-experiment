# -*- coding: utf-8 -*-
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"D:\My World\Study\项目\文风\code")
import check_r26 as C  # noqa: E402

p = Path(r"D:\My World\Study\项目\文风\results\samples_r26") / (sys.argv[1] if len(sys.argv) > 1 else "s4n4.md")
t = p.read_text(encoding="utf-8").strip()
ps = [x for x in re.split(r"\n\s*\n", t) if x.strip()]
for i, para in enumerate(ps, 1):
    last = C.sentences(para)[-1]
    print(f"P{i:<2} {C.n_cjk(last):2d} {last}")
