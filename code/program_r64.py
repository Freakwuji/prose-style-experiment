# -*- coding: utf-8 -*-
"""R64：最小改动实验 —— 在 t 的轴优化提示词后追加「不许整齐 + 结尾不总结」，重新生成 4 份，
        与 t、与 r44 各做双侧 2AFC。
R65：机制检验（H 问句）——uneven 臂 vs 真人，看"不整齐"是否也能在"像人类"问句上得分。
"""
from __future__ import annotations

import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
import program_r60 as G  # noqa: E402

OUT = ROOT / "results" / "samples_r64"
TPROMPT = ROOT / "results" / "prompts_r27" / "new_s1n4.txt"


def r64(doc):
    OUT.mkdir(parents=True, exist_ok=True)
    base = TPROMPT.read_text(encoding="utf-8")
    prompt = f"{base}\n\n{G.UNEVEN}\n"
    for i in range(1, 5):
        f = OUT / f"s{i}hyb.md"
        if f.exists() and len(f.read_text(encoding="utf-8")) > 400:
            continue
        txt = G.gen(prompt)
        n = len(re.findall(r"[\u4e00-\u9fa5]", txt))
        print(f"  hyb s{i}: {n} 汉字")
        if n >= 600:
            f.write_text(txt, encoding="utf-8")
        time.sleep(2)
    hyb = sorted(OUT.glob("s*hyb.md"))
    print(f"  hyb {len(hyb)} 份")
    if hyb:
        P.run(doc, "R64t", P.build_pairs(hyb, P.tfiles(), n_per=2, limit=8),
              {"L": P.FRAMES["L"]}, "deepseek-flash", "hyb")
        P.run(doc, "R64r", P.build_pairs(hyb, P.r44_files(), n_per=2, limit=8),
              {"L": P.FRAMES["L"]}, "deepseek-flash", "hyb")


def r65(doc):
    uneven = sorted(G.OUT.glob("s*uneven.md"))
    rel = P.real_files()
    # 用"不整齐"臂对真人，H 问句（左臂=uneven）
    pairs = P.build_pairs(uneven, rel, n_per=1, limit=24)
    P.run(doc, "R65", pairs, {"H": P.FRAMES["H"]}, "deepseek-flash", "uneven臂")


if __name__ == "__main__":
    rounds = sys.argv[1:] or ["R64", "R65"]
    doc = P.load()
    for r in rounds:
        {"R64": r64, "R65": r65}.get(r, lambda _: None)(doc)
