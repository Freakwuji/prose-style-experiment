# -*- coding: utf-8 -*-
"""R104：真人 vs d_uneven（L）加功效到 n≈48 —— 这是 2B 最核心的"离真人多远"读数。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"
OUT66 = ROOT / "results" / "samples_r66"


def r104(doc):
    du = sorted(OUT66.glob("s*du.md"))
    P.run(doc, "R104", P.build_pairs(P.real_files(), du, n_per=4, limit=48),
          {"L": Q_L}, "deepseek-flash", "real")


if __name__ == "__main__":
    r104(P.load())
