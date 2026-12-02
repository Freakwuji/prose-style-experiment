# -*- coding: utf-8 -*-
import pathlib
import re

P = pathlib.Path("code/program_r53.py")
s = P.read_text(encoding="utf-8")
start = s.index("def check_gates(")
new_fn = '''def check_gates(doc, rnd: str) -> list[str]:
    """分侧门限：只有两侧方向相反且差距大才判"位置主导"；两侧同向属一致信号。"""
    warns = []
    recs = {k: v for k, v in doc["data"].get(rnd, {}).items()
            if isinstance(v, dict) and v.get("pick") in ("A", "B")}
    for f in sorted({k.split("|")[1] for k in recs if k.count("|") >= 2}):
        aw = an = bw = bn = 0
        for k, v in recs.items():
            if f"|{f}|" not in k:
                continue
            won = (v["pick"] == "A") if v["left_is_A"] else (v["pick"] == "B")
            if v["left_is_A"]:
                an += 1; aw += won
            else:
                bn += 1; bw += won
        if not an or not bn:
            warns.append(f"{rnd}/{f}: 单侧数据（A {an}, B {bn}），不可判")
            continue
        ra, rb = aw / an, bw / bn
        n = an + bn
        rate = (ra + rb) / 2
        disagree = (ra - 0.5) * (rb - 0.5) < 0 and abs(ra - rb) >= 0.5
        if disagree:
            warns.append(f"{rnd}/{f}: 位置主导（A {ra:.0%} vs B {rb:.0%}）→ 不可判")
        if n < 24 and rate in (0.0, 1.0):
            warns.append(f"{rnd}/{f}: 极端一致 {rate:.0%}（n={n}）→ 先查输入是否完整")
    return warns
'''
s = s[:start] + new_fn
P.write_text(s, encoding="utf-8")
print("check_gates rewritten")
