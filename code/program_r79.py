# -*- coding: utf-8 -*-
"""R79：并集臂（deepseek + 具体压倒形容 + 不许整齐/不总结），测得 vs d_uneven、d_spec、d
R80：real vs uneven（L 问句），补全"与真人差距"表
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

OUT = ROOT / "results" / "samples_r79"
OUT66 = ROOT / "results" / "samples_r66"
OUT69 = ROOT / "results" / "samples_r69"
S28 = ROOT / "results" / "samples_r28"


def r79(doc):
    OUT.mkdir(parents=True, exist_ok=True)
    prompt = f"{Q.SCENE}\n\n{Q.SPEC}\n\n{Q.UNEVEN}\n\n要求约 1200 字，一次成稿。"
    for i in range(1, 7):
        f = OUT / f"s{i}db.md"
        if f.exists() and len(f.read_text(encoding="utf-8")) > 400:
            continue
        txt = R66.gen_model(prompt, "deepseek-flash")
        n = len(re.findall(r"[\u4e00-\u9fa5]", txt))
        print(f"  d_both s{i}: {n} 汉字")
        if n >= 600:
            f.write_text(txt, encoding="utf-8")
        time.sleep(2)
    db = sorted(OUT.glob("s*db.md"))
    du = sorted(OUT66.glob("s*du.md"))
    ds = sorted(OUT69.glob("s*ds.md"))
    d = [S28 / f"s{i}d.md" for i in range(1, 7) if (S28 / f"s{i}d.md").exists()]
    print(f"  d_both {len(db)} 份")
    if not db:
        return
    P.run(doc, "R79u", P.build_pairs(db, du, n_per=1, limit=12),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "d_both")
    P.run(doc, "R79s", P.build_pairs(db, ds, n_per=1, limit=12),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "d_both")
    P.run(doc, "R79d", P.build_pairs(db, d, n_per=2, limit=12),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "d_both")


def r80(doc):
    uneven = sorted(Q.OUT.glob("s*uneven.md"))
    P.run(doc, "R80", P.build_pairs(P.real_files(), uneven, n_per=1, limit=24),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "real")


if __name__ == "__main__":
    rounds = sys.argv[1:] or ["R79", "R80"]
    doc = P.load()
    for r in rounds:
        {"R79": r79, "R80": r80}.get(r, lambda _: None)(doc)
