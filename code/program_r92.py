# -*- coding: utf-8 -*-
"""R92–R94：判者时间稳定性复核（与今日早先读数逐条对照）。

R92 = R45 原样（real_0 vs r44，H 问句）    早先：r44 胜 79%
R93 = R43/R56 原样（r44 vs t，L 问句）      早先：r44 胜 81–84%
R94 = R38 原样（c vs t，L 问句）            早先：c 胜 37.5%（t 胜 62.5%）

若读数发生大幅漂移，则今日全部结论都需按时间分段解释。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

Q_T = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"


def r92(doc):
    P.run(doc, "R92", P.build_pairs(P.real_files(), P.r44_files(), n_per=1, limit=24),
          {"H": P.FRAMES["H"]}, "deepseek-flash", "real")


def r93(doc):
    P.run(doc, "R93", P.build_pairs(P.r44_files(), P.tfiles(), n_per=2, limit=16),
          {"L": Q_T}, "deepseek-flash", "r44")


def r94(doc):
    P.run(doc, "R94", P.build_pairs(P.cfiles(), P.tfiles(), n_per=2, limit=16),
          {"L": Q_T}, "deepseek-flash", "c")


if __name__ == "__main__":
    rounds = sys.argv[1:] or ["R92", "R93", "R94"]
    doc = P.load()
    for r in rounds:
        {"R92": r92, "R93": r93, "R94": r94}.get(r, lambda _: None)(doc)
