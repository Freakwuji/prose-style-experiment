# -*- coding: utf-8 -*-
"""分句结构：作者窗口 vs 我的各臂——平均分句字数、每句分句数、逗号密度。

只读。用法：python code/clause_stats.py
"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

from gate_axes import CLAUSE, CJK, SENT, clean_len  # noqa: E402
from gate_calibration import author_windows  # noqa: E402

ARMS = {
    "N4(r26)": ["samples_r26"],
    "N6(r36+r38)": ["samples_r36", "samples_r38"],
    "N7(r46+r51)": ["samples_r46", "samples_r51"],
    "N8(r58)": ["samples_r58"],
}


def stats(texts: list[str]) -> tuple[float, float, float]:
    cl, sent_n, chars = [], 0, 0
    commas = 0
    for t in texts:
        flat = re.sub(r"\s", "", t)
        chars += len(CJK.findall(flat))
        commas += flat.count("，")
        for s in SENT.split(flat):
            if not s:
                continue
            sent_n += 1
            for c in CLAUSE.findall(s):
                if CJK.search(c):
                    cl.append(clean_len(c))
    return st.mean(cl), len(cl) / max(sent_n, 1), commas * 1000 / max(chars, 1)


def main() -> int:
    L = author_windows(120)
    corpus = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
    raw = corpus.read_text(encoding="utf-8", errors="ignore")
    wins = []
    for i in range(0, len(raw) - 1000, 1000):
        c = raw[i:i + 1000]
        if len(CJK.findall(c)) / 1000 < 0.82 or c.count("\n") < 2:
            continue
        wins.append(c)
    step = max(1, len(wins) // 120)
    wins = wins[::step][:120]
    a, b, c = stats(wins)
    per = [stats([w])[0] for w in wins]
    per.sort()
    lo, hi = per[int(len(per) * .25)], per[int(len(per) * .75)]
    print("对象                     平均分句字数   每句分句数   ，/千字")
    print(f"{'刘慈欣窗口(n=' + str(len(wins)) + ')':22s} {a:12.2f} {b:11.2f} {c:9.1f}")
    print(f"  → 分句平均字数的作者带：[{lo:.2f}, {hi:.2f}]（P25–P75，逐窗算）")
    for name, dirs in ARMS.items():
        texts = []
        for d in dirs:
            for p in sorted((ROOT / "results" / d).glob("*.md")):
                texts.append(p.read_text(encoding="utf-8-sig"))
        if not texts:
            continue
        a, b, c = stats(texts)
        print(f"{name:22s} {a:12.2f} {b:11.2f} {c:9.1f}")
    print("\n读法：我的平均分句字数远低于作者同行（引语与短句会把均值拉低），")
    print("而 ，/千字 高出 1.5 倍——两者是同一件事：我把一个意思切成更多更短的块。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
