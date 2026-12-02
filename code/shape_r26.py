# -*- coding: utf-8 -*-
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"D:\My World\Study\项目\文风\code")
import check_r26 as C  # noqa: E402

for name in sys.argv[1:]:
    p = Path(r"D:\My World\Study\项目\文风\results\samples_r26") / name
    t = p.read_text(encoding="utf-8").strip()
    ps = [x for x in re.split(r"\n\s*\n", t) if x.strip()]
    print(f"== {name}")
    alll: list[int] = []
    for i, para in enumerate(ps, 1):
        ls = [C.n_cjk(s) for s in C.sentences(para)]
        alll += ls
        print(f"  P{i}: {ls}  合计 {sum(ls)}")
    q = sum(C.n_cjk(m) for m in re.findall(r"[“「][^”」]*[」”]", t))
    long40 = sum(1 for n in alll if n >= 40)
    long60 = sum(1 for n in alll if n >= 60)
    print(f"  句 {len(alll)}｜长40 {long40}｜长60 {long60}｜引号 {q / C.n_cjk(t):.1%}｜字 {C.n_cjk(t)}")
