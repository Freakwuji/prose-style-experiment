# -*- coding: utf-8 -*-
"""R84：把生成臂放到"作者特异性"尺子上 —— 生成臂 vs 王晋康，问「哪段更像刘慈欣」。

若某臂 > 50%，说明它在判者眼里比一位真实的同代科幻作者更"像刘慈欣"。
R85：R83Liu 加样本（改成 24 对），收紧"刘 vs 王 83.3%"这一读数。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402
import program_r53 as P  # noqa: E402
from program_r83 import LIU, WANG_DIR, windows_from  # noqa: E402

S28 = ROOT / "results" / "samples_r28"
OUT66 = ROOT / "results" / "samples_r66"
Q_LIU = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"


def wang_windows(n: int) -> list[str]:
    out = []
    for f in sorted(WANG_DIR.glob("*.txt")):
        w = windows_from(f.read_text(encoding="utf-8", errors="ignore"), 1)
        if w:
            out.append(w[0])
        if len(out) >= n:
            break
    return out


def r84(doc):
    wang = wang_windows(12)
    du = sorted(OUT66.glob("s*du.md"))
    r44 = P.r44_files()
    pairs_du = [(f"du{i}-w{i}", du[i % len(du)], wang[i]) for i in range(min(len(wang), 12))]
    pairs_r44 = [(f"r{i}-w{i}", r44[i % len(r44)], wang[i]) for i in range(min(len(wang), 12))]
    P.run(doc, "R84du", pairs_du, {"Q": Q_LIU}, "deepseek-flash", "d_uneven vs 王晋康")
    P.run(doc, "R84r44", pairs_r44, {"Q": Q_LIU}, "deepseek-flash", "r44 vs 王晋康")
    d = [S28 / f"s{i}d.md" for i in range(1, 7) if (S28 / f"s{i}d.md").exists()]
    pairs_d = [(f"d{i}-w{i}", d[i % len(d)], wang[i]) for i in range(min(len(wang), 12))]
    P.run(doc, "R84d", pairs_d, {"Q": Q_LIU}, "deepseek-flash", "d vs 王晋康")


def r85(doc):
    liu = windows_from(LIU.read_text(encoding="utf-8", errors="ignore"), 26)
    wang = wang_windows(26)
    n = min(len(liu), len(wang), 24)
    pairs = [(f"liu{i}-wang{i}", liu[i], wang[i]) for i in range(n)]
    P.run(doc, "R85", pairs, {"Q": Q_LIU}, "deepseek-flash", "刘慈欣 vs 王晋康")


if __name__ == "__main__":
    rounds = sys.argv[1:] or ["R84", "R85"]
    doc = P.load()
    for r in rounds:
        {"R84": r84, "R85": r85}.get(r, lambda _: None)(doc)
