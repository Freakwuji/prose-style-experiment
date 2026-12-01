# -*- coding: utf-8 -*-
"""量人评第三轮新指出的三类问题（F-10 / F-12 / F-13 / F-14）。

  three_short  三连短分句：同一句里连续 ≥3 个逗号分句，每个 ≤8 字（动作排比）
  quote_len    引号内平均句长（字）
  quote_short  引号内 ≤8 字句占比（%）
  caus_link    「让/使得/于是/所以/结果」密度（因果直白）
  dlg_jump     相邻两轮引号对话的实词重合率（%），越低越"跳跃"
"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from audit_tier1 import CORPUS  # noqa: E402

SENT = re.compile(r"(?<=[。！？])")
CLAUSE = re.compile(r"[^，。！？；：]+")
QUOTE = re.compile(r"[“「]([^”」]{1,300})[”」]")
CJK = re.compile(r"[\u4e00-\u9fa5]")


def metrics(t: str) -> dict[str, float]:
    t = re.sub(r"\s", "", t)
    n = len(t) or 1
    three = 0
    for s in SENT.split(t):
        cl = [c for c in CLAUSE.findall(s) if CJK.search(c)]
        run = 0
        for c in cl:
            if len(c) <= 8:
                run += 1
                if run == 3:
                    three += 1
            else:
                run = 0
    quotes = QUOTE.findall(t)
    qs = []
    for q in quotes:
        qs.extend([x for x in SENT.split(q) if x])
    qlens = [len(re.sub(r"[^\u4e00-\u9fa5]", "", x)) for x in qs]
    caus = len(re.findall(r"让|使得|于是|所以|结果是|这样一来", t))
    # 相邻两轮对话的实词重合
    STOP = set("的了着过是在和就都也这那他她我你吗呢吧啊不没很更")
    w = [set(x for x in re.findall(r"[\u4e00-\u9fa5]{2}", q) if not (set(x) & STOP)) for q in quotes]
    jump = 0
    if len(w) >= 2:
        same = sum(1 for a, b in zip(w, w[1:]) if a & b)
        jump = 100 * same / (len(w) - 1)
    return {
        "three_short": three * 1000 / n,
        "quote_len": st.mean(qlens) if qlens else 0.0,
        "quote_short%": 100 * sum(1 for x in qlens if x <= 8) / max(len(qlens), 1),
        "caus_link": caus * 1000 / n,
        "dlg_jump%": jump,
    }


def pool(n=200):
    raw = CORPUS.read_text(encoding="utf-8", errors="replace")
    out, i = [], 0
    while len(out) < n and i < len(raw) - 1000:
        c = raw[i:i + 1000]
        i += 400
        if len(CJK.findall(c)) < 820 or c.count("\n") < 3:
            continue
        out.append(metrics(c))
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
            arms[label] = metrics(p.read_text(encoding="utf-8"))
    print(f"{'指标':<13}{'P10':>7}{'中位':>7}{'P90':>7}" + "".join(f"{a:>9}" for a in arms))
    for k in md:
        line = f"{k:<13}{lo[k]:>7.1f}{md[k]:>7.1f}{hi[k]:>7.1f}"
        for a in arms:
            v = arms[a][k]
            line += f"{v:>8.1f}" + ("" if lo[k] <= v <= hi[k] else "!")
        print(line)
    print("\n! = 出带")
    return 0


if __name__ == "__main__":
    sys.exit(main())
