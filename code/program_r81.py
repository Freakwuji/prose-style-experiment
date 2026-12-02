# -*- coding: utf-8 -*-
"""R81：d_both 补到 12 份，与 d_uneven、d_spec 各测 n≈24 对双向，定"并集是否更好"。
R82：最终 BT 排序（含 d_both）。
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


def r81(doc):
    prompt = f"{Q.SCENE}\n\n{Q.SPEC}\n\n{Q.UNEVEN}\n\n要求约 1200 字，一次成稿。"
    for i in range(7, 13):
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
    print(f"  d_both {len(db)} / d_uneven {len(du)} / d_spec {len(ds)}")
    P.run(doc, "R81u", P.build_pairs(db, du, n_per=1, limit=24),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "d_both")
    P.run(doc, "R81s", P.build_pairs(db, ds, n_per=1, limit=24),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "d_both")


if __name__ == "__main__":
    rounds = sys.argv[1:] or ["R81"]
    doc = P.load()
    for r in rounds:
        {"R81": r81}.get(r, lambda _: None)(doc)
