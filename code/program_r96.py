# -*- coding: utf-8 -*-
"""R96：重跑被 Path 污染的两组（本次全部传文本，不传 Path）。

(a) 生成臂 vs 王晋康，问「更像刘慈欣」—— 检验生成臂是否真的 0/24
(b) r44 / uneven vs 刘慈欣干净语料窗口，H 问句 —— 检验"生成臂在 H 下胜真人"是否只在 excerpts 上成立
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
import program_r60 as Q  # noqa: E402
from program_r83 import LIU, windows_from  # noqa: E402
from program_r84 import wang_windows  # noqa: E402

Q_LIU = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"
Q_H = "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。"
OUT66 = ROOT / "results" / "samples_r66"


def txt(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def r96a(doc):
    wang = wang_windows(12)
    du = [txt(p) for p in sorted(OUT66.glob("s*du.md"))]
    r44 = [txt(p) for p in P.r44_files()]
    d = [txt(p) for p in sorted((ROOT / "results" / "samples_r28").glob("s*d.md"))]
    n = 12
    for name, arm in (("du", du), ("r44", r44), ("d", d)):
        pairs = [(f"{name}{i}", arm[i % len(arm)], wang[i]) for i in range(n)]
        P.run(doc, f"R96a{name}", pairs, {"Q": Q_LIU}, "deepseek-flash", f"{name} vs 王晋康")


def r96b(doc):
    liu = windows_from(LIU.read_text(encoding="utf-8", errors="ignore"), 14)
    r44 = [txt(p) for p in P.r44_files()]
    uneven = [txt(p) for p in sorted(Q.OUT.glob("s*uneven.md"))]
    n = 12
    P.run(doc, "R96br44", [(f"r{i}", r44[i % len(r44)], liu[i]) for i in range(n)],
          {"Q": Q_H}, "deepseek-flash", "r44 vs 刘慈欣(语料)")
    P.run(doc, "R96bun", [(f"u{i}", uneven[i % len(uneven)], liu[i]) for i in range(n)],
          {"Q": Q_H}, "deepseek-flash", "uneven vs 刘慈欣(语料)")


if __name__ == "__main__":
    doc = P.load()
    for r in (sys.argv[1:] or ["R96a", "R96b"]):
        {"R96a": r96a, "R96b": r96b}.get(r, lambda _: None)(doc)
