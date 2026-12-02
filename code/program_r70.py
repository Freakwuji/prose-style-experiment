# -*- coding: utf-8 -*-
"""R70：d_spec 补齐到 10 份，与 d、与 d_uneven 各测（L 问句，双侧）
R72：d_uneven vs 真人（L 问句）—— 合并杠杆后离真人还有多远
R73：d_uneven vs r44 加功效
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
import program_r60 as Q  # noqa: E402
import program_r66 as R66  # noqa: E402

S28 = ROOT / "results" / "samples_r28"
OUT66 = ROOT / "results" / "samples_r66"
OUT69 = ROOT / "results" / "samples_r69"


def r70(doc):
    prompt = f"{Q.SCENE}\n\n{Q.SPEC}\n\n要求约 1200 字，一次成稿。"
    for i in range(5, 11):
        f = OUT69 / f"s{i}ds.md"
        if f.exists() and len(f.read_text(encoding="utf-8")) > 400:
            continue
        txt = R66.gen_model(prompt, "deepseek-flash")
        n = len(re.findall(r"[\u4e00-\u9fa5]", txt))
        print(f"  d_spec s{i}: {n} 汉字")
        if n >= 600:
            f.write_text(txt, encoding="utf-8")
        time.sleep(2)
    ds = sorted(OUT69.glob("s*ds.md"))
    du = sorted(OUT66.glob("s*du.md"))
    d = [S28 / f"s{i}d.md" for i in range(1, 7) if (S28 / f"s{i}d.md").exists()]
    print(f"  d_spec {len(ds)} / d_uneven {len(du)} / d {len(d)}")
    P.run(doc, "R70d", P.build_pairs(ds, d, n_per=2, limit=20),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "d_spec")
    P.run(doc, "R70u", P.build_pairs(ds, du, n_per=2, limit=20),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "d_spec")


def r72(doc):
    du = sorted(OUT66.glob("s*du.md"))
    P.run(doc, "R72", P.build_pairs(P.real_files(), du, n_per=1, limit=24),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "real")


def r73(doc):
    du = sorted(OUT66.glob("s*du.md"))
    P.run(doc, "R73", P.build_pairs(du, P.r44_files(), n_per=2, limit=16),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "d_uneven")


if __name__ == "__main__":
    rounds = sys.argv[1:] or ["R70", "R72", "R73"]
    doc = P.load()
    for r in rounds:
        {"R70": r70, "R72": r72, "R73": r73}.get(r, lambda _: None)(doc)
