# -*- coding: utf-8 -*-
"""单份样本的句账本（段内每句字数）。目录可用 R26_DIR 覆盖。

用法：python code\shape_r26.py s1n4.md [s2n4.md ...]
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.stdout.reconfigure(encoding="utf-8")
import check_r26 as C  # noqa: E402

BASE = Path(os.environ["R26_DIR"]) if os.environ.get("R26_DIR") else C.SAMPLES
for name in sys.argv[1:]:
    p = BASE / name
    t = p.read_text(encoding="utf-8").strip()
    ps = [x for x in t.split("\n\n") if x.strip()]
    print(f"== {name}")
    tot = 0
    for i, para in enumerate(ps, 1):
        ss = C.sentences(para)
        lens = [C.n_cjk(x) for x in ss]
        tot += len(ss)
        print(f"  P{i}: {lens}  合计 {sum(lens)}")
    print(f"  句 {tot}｜长40 {sum(1 for x in C.sentences(t) if C.n_cjk(x) >= 40)}"
          f"｜长60 {sum(1 for x in C.sentences(t) if C.n_cjk(x) >= 60)}"
          f"｜引号 {t.count('“') and round(sum(C.n_cjk(x) for x in C.sentences(t) if '“' in x) / C.n_cjk(t) * 100, 1) or 0}%"
          f"｜字 {C.n_cjk(t)}")
