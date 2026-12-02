# -*- coding: utf-8 -*-
"""R127（零 API）：追两个异常。

A) 真人低分段（R126 中 35/35/38/38 的 4 段）：看它们的句法特征——是否对话密集、是否某部作品。
B) meta 臂的"恒定分"（1–10 全 7、1–100 全 62）：是否真的风格坍缩？
   用两两相似度（句长序列 + 字符 3-gram Jaccard）与 d_uneven 对照。
"""
from __future__ import annotations

import itertools
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from program_r83 import LIU  # noqa: E402

S66 = ROOT / "results" / "samples_r66"
S125 = ROOT / "results" / "samples_r125"
LOW = {1, 2, 7, 8}          # R126 中 35,35,38,38 的索引
SCORES = [95, 35, 35, 95, 92, 95, 95, 38, 38, 85, 85, 65, 85, 92]


def lens(t: str) -> list[int]:
    return [len(re.sub(r"\s", "", s)) for s in re.split(r"(?<=[。！？…])", t) if s.strip()]


def feat(t: str) -> dict:
    L = lens(t)
    return {"句长": st.mean(L) if L else 0, "长句%": sum(1 for x in L if x > 45) / max(len(L), 1) * 100,
            "引号": (t.count("「") + t.count("“") + t.count("『")) / max(len(t), 1) * 100,
            "对话行%": sum(1 for p in t.split("\n") if p.strip()[:1] in "「“『") / max(len([p for p in t.split("\n") if p.strip()]), 1) * 100}


def jac(a: str, b: str, k: int = 3) -> float:
    A = {a[i:i + k] for i in range(0, len(a) - k, 2)}
    B = {b[i:i + k] for i in range(0, len(b) - k, 2)}
    return len(A & B) / max(len(A | B), 1)


def main():
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    print("A) 真人 14 段逐段：分数 / 句长 / 长句% / 引号 / 对话行%")
    for i in range(14):
        t = raw[i * 5000:i * 5000 + 900]
        f = feat(t)
        tag = "← 低分" if i in LOW else ""
        print(f"  #{i:<2} 分={SCORES[i]:>3}  句长={f['句长']:>5.1f}  长句%={f['长句%']:>5.1f}  "
              f"引号={f['引号']:>4.2f}  对话行%={f['对话行%']:>5.1f}  {tag}")

    print("\nB) 组内两两相似度（句长序列 L1 距离 / 字符 3-gram Jaccard）")
    for name, folder, pat in (("meta", S125, "meta_*.md"), ("d_uneven", S66, "s*du.md")):
        ts = [p.read_text(encoding="utf-8") for p in sorted(folder.glob(pat))]
        if len(ts) < 2:
            continue
        jacs, l1s = [], []
        for a, b in itertools.combinations(ts, 2):
            jacs.append(jac(a, b))
            la, lb = lens(a)[:40], lens(b)[:40]
            m = min(len(la), len(lb))
            l1s.append(sum(abs(x - y) for x, y in zip(la[:m], lb[:m])) / max(m, 1))
        print(f"  {name:<10} n={len(ts)}  Jaccard 均值 {st.mean(jacs):.3f}  句长L1 均值 {st.mean(l1s):.2f}"
              f"  各篇平均句长 {[round(st.mean(lens(t)),1) for t in ts]}")


if __name__ == "__main__":
    main()
