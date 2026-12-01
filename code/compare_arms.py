# -*- coding: utf-8 -*-
"""一次性对比：N2 / N3 / N4 在「翻译腔」五轴上的数值 + 人类带。"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from audit_tier1 import CORPUS  # noqa: E402

SENT = re.compile(r"(?<=[。！？])")
CL = re.compile(r"[^，。！？；：\u201c\u201d]+")
STOP = set("的了在是有和就都也这那他她我你吗呢吧啊")
CJK = re.compile(r"[\u4e00-\u9fa5]")


def m(t: str) -> dict[str, float]:
    t = re.sub(r"\s", "", t)
    n = len(t) or 1
    ss = [s for s in SENT.split(t) if s]
    cl = [re.sub(r"[^\u4e00-\u9fa5]", "", c) for c in CL.findall(t)]
    cl = [c for c in cl if c]
    ana = sum(1 for a, b in zip(cl, cl[1:]) if a[-1] == b[0] and a[-1] not in STOP)
    L = [len(re.sub(r"[“”]", "", s)) for s in ss] or [0]
    return {
        "de_comp": len(re.findall(r"得(?!像|跟|仿佛|如同|似)", t)) * 1000 / n,
        "ana": ana * 1000 / n,
        "post_sim": len(re.findall(r"得(?:像|跟|仿佛|如同|似)", t)) * 1000 / n,
        "ba": t.count("把") * 1000 / n,
        "frag%": 100 * sum(1 for c in cl if len(c) <= 3) / max(len(cl), 1),
        "cv": st.pstdev(L) / max(st.mean(L), 1e-9),
    }


def pool(n_want: int = 200):
    raw = CORPUS.read_text(encoding="utf-8", errors="replace")
    out, i = [], 0
    while len(out) < n_want and i < len(raw) - 1000:
        c = raw[i:i + 1000]
        i += 400
        if len(CJK.findall(c)) < 820 or c.count("\n") < 3:
            continue
        out.append(m(c))
    return out


def pct(v, p):
    s = sorted(v)
    k = (len(s) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def main() -> int:
    H = pool()
    lo = {k: pct([h[k] for h in H], .1) for k in H[0]}
    md = {k: pct([h[k] for h in H], .5) for k in H[0]}
    hi = {k: pct([h[k] for h in H], .9) for k in H[0]}
    arms = {}
    for label, rel in (
        ("E s1", "results/samples_r7/s1e.md"),
        ("N2 s1", "results/samples_r23/s1n2.md"),
        ("N3 s1", "results/samples_r24/s1n3.md"),
        ("N4 s1", "results/samples_r25/s1n4.md"),
        ("N4 s2", "results/samples_r25/s2n4.md"),
    ):
        p = ROOT / rel
        if p.exists():
            arms[label] = m(p.read_text(encoding="utf-8"))
    print(f"{'指标':<10}{'P10':>7}{'中位':>7}{'P90':>7}" + "".join(f"{a:>9}" for a in arms))
    for k in md:
        line = f"{k:<10}{lo[k]:>7.2f}{md[k]:>7.2f}{hi[k]:>7.2f}"
        for a in arms:
            v = arms[a][k]
            line += f"{v:>8.2f}" + ("" if lo[k] <= v <= hi[k] else "!")
        print(line)
    print("\n! = 出带（人类 P10–P90）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
