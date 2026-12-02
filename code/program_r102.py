# -*- coding: utf-8 -*-
"""R102：最后两处加功效。
(a) r44 vs d（L）：此前 r44 只胜 31.2%（n=32），扩到 n≈64
(b) 刘慈欣 vs 王晋康（L 问刘）：此前 75%（n=48），扩到 n≈72 并用不同窗口组
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from program_r83 import LIU, windows_from  # noqa: E402
from program_r84 import wang_windows  # noqa: E402

Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"
S28 = ROOT / "results" / "samples_r28"


def r102a(doc):
    d = [S28 / f"s{i}d.md" for i in range(1, 7) if (S28 / f"s{i}d.md").exists()]
    P.run(doc, "R102a", P.build_pairs(P.r44_files(), d, n_per=4, limit=32),
          {"L": Q_L}, "deepseek-flash", "r44")


def r102b(doc):
    liu = windows_from(LIU.read_text(encoding="utf-8", errors="ignore"), 46)
    wang = wang_windows(46)
    liu2 = liu[26:]                                    # 用未用过的窗口
    n = min(len(liu2), len(wang), 24)
    pairs = [(f"l{i}-w{i}", liu2[i], wang[i]) for i in range(n)]
    print(f"  刘窗口 {len(liu2)}，王窗口 {len(wang)}，配对 {len(pairs)}")
    P.run(doc, "R102b", pairs, {"L": Q_L}, "deepseek-flash", "刘慈欣")


if __name__ == "__main__":
    rounds = sys.argv[1:] or ["R102a", "R102b"]
    doc = P.load()
    for r in rounds:
        {"R102a": r102a, "R102b": r102b}.get(r, lambda _: None)(doc)
