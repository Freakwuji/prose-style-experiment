# -*- coding: utf-8 -*-
"""R61：real vs d（deepseek 臂），L 问句，24 对 × 双向
R62：消融臂加样本（spec/uneven 各再生成 6 份），再测 vs t 与 vs spec

spec 臂首轮 n=4，结论（56%）功效不足，必须扩。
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

OUT = G.OUT
S28 = ROOT / "results" / "samples_r28"


def r61(doc):
    d = [S28 / f"s{i}d.md" for i in range(1, 7) if (S28 / f"s{i}d.md").exists()]
    P.run(doc, "R61", P.build_pairs(P.real_files(), d, n_per=2, limit=24),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "real")


def r62(doc):
    for name, extra in (("spec", G.SPEC), ("uneven", G.UNEVEN)):
        for i in range(5, 11):
            f = OUT / f"s{i}{name}.md"
            if f.exists() and len(f.read_text(encoding="utf-8")) > 400:
                continue
            txt = G.gen(f"{G.SCENE}\n\n{extra}\n\n要求约 1200 字，一次成稿。")
            n = len(re.findall(r"[\u4e00-\u9fa5]", txt))
            print(f"  {name} s{i}: {n} 汉字")
            if n >= 600:
                f.write_text(txt, encoding="utf-8")
            time.sleep(2)
    spec = sorted(OUT.glob("s*spec.md"))
    uneven = sorted(OUT.glob("s*uneven.md"))
    print(f"  spec {len(spec)} 份 / uneven {len(uneven)} 份")
    P.run(doc, "R62s", P.build_pairs(spec, P.tfiles(), n_per=2, limit=16),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "spec臂")
    P.run(doc, "R62u", P.build_pairs(uneven, P.tfiles(), n_per=2, limit=16),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "uneven臂")


if __name__ == "__main__":
    rounds = sys.argv[1:] or ["R61", "R62"]
    doc = P.load()
    for r in rounds:
        {"R61": r61, "R62": r62}.get(r, lambda _: None)(doc)
