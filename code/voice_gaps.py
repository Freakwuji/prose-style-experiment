# -*- coding: utf-8 -*-
"""句长 / 语气缺口 / 14 轴复算——三张表。

一、句长对照：作者 vs 各臂（句均长、。/千字、句长 P10/P50/P90）
二、语气缺口：？ ！ … 她、引语、比喻——那些 13 轴里没有、却决定「像不像人」的东西
三、14 轴复算：13 轴在带数 + 第 14 轴（分句均长）→ x/14

只读。用法：python code/voice_gaps.py
"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

from gate_axes import CLAUSE, CJK, SENT, axes, clean_len  # noqa: E402
from gate_calibration import author_windows  # noqa: E402

L = author_windows(120)
KEYS = list(L[0])


def q(v, f):
    v = sorted(v)
    k = (len(v) - 1) * f
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


BAND = {k: (q([w[k] for w in L], .25), q([w[k] for w in L], .75)) for k in KEYS}
CL_LO, CL_HI = 10.29, 12.19  # 第 14 轴作者带（clause_stats.py 逐窗算）

ARMS = {
    "N4(r26)": ["samples_r26"],
    "N6(r36+r38)": ["samples_r36", "samples_r38"],
    "N7(r46+r51)": ["samples_r46", "samples_r51"],
    "N8(r58)": ["samples_r58"],
    "N9(r71)": ["samples_r71"],
    "N10(r76)": ["samples_r76"],
}


def corpus_windows(n: int = 120) -> list[str]:
    raw = (ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt").read_text(
        encoding="utf-8", errors="ignore")
    w = []
    for i in range(0, len(raw) - 1000, 1000):
        c = raw[i:i + 1000]
        if len(CJK.findall(c)) / 1000 < 0.82 or c.count("\n") < 2:
            continue
        w.append(c)
    step = max(1, len(w) // n)
    return w[::step][:n]


def sent_stats(texts: list[str]) -> dict:
    lens, ncjk, ncl, nsent = [], 0, 0, 0
    q_marks = ex_marks = ell = she = quote_chars = sim = 0
    for t in texts:
        flat = re.sub(r"\s", "", t)
        ncjk += len(CJK.findall(flat))
        q_marks += flat.count("？")
        ex_marks += flat.count("！")
        ell += flat.count("…")
        she += flat.count("她")
        sim += len(re.findall(r"像|如同|仿佛|好似", flat))
        for m in re.finditer(r"[“\"]([^”\"]{0,120})[”\"]", flat):
            quote_chars += len(m.group(1))
        for s in SENT.split(flat):
            if not s.strip():
                continue
            nsent += 1
            lens.append(clean_len(s))
            for c in CLAUSE.findall(s):
                if CJK.search(c):
                    ncl += 1
    k = max(ncjk, 1)
    return {
        "句均长": st.mean(lens),
        "句P10": q(lens, .10), "句P50": q(lens, .50), "句P90": q(lens, .90),
        "。/千字": flat_count(texts, "。") * 1000 / k,
        "？": q_marks * 1000 / k, "！": ex_marks * 1000 / k,
        "…": ell * 1000 / k, "她": she * 1000 / k,
        "引语%": quote_chars * 100 / k, "比喻/千字": sim * 1000 / k,
        "分句均长": ncjk / max(ncl, 1),
    }


def flat_count(texts: list[str], ch: str) -> int:
    return sum(re.sub(r"\s", "", t).count(ch) for t in texts)


def arm_texts(dirs: list[str]) -> list[str]:
    out = []
    for d in dirs:
        for p in sorted((ROOT / "results" / d).glob("*.md")):
            out.append(p.read_text(encoding="utf-8-sig"))
    return out


def main() -> int:
    A = sent_stats(corpus_windows())
    print("一、句长与语气缺口（作者 vs 各臂）")
    hdr = ("对象", "句均长", "句P10", "句P50", "句P90", "。/千字", "？", "！", "…", "她",
           "引语%", "比喻/千字", "分句均长")
    print("".join(f"{h:>10s}" for h in hdr))
    rows = [("作者(120窗)", A)] + [(k, sent_stats(arm_texts(v))) for k, v in ARMS.items()]
    for name, r in rows:
        print(f"{name:>10s}" + "".join(
            f"{r[h]:>10.2f}" for h in hdr[1:]))

    print("\n二、14 轴复算（13 轴在带数 + 第 14 轴是否入带）")
    print(f"{'臂':>12s}{'13轴在带':>10s}{'分句均长':>10s}{'第14轴':>8s}{'x/14':>8s}")
    for name, dirs in ARMS.items():
        texts = arm_texts(dirs)
        per = [axes(t) for t in texts]
        per = [a for a in per if a]
        if not per:
            continue
        ok13 = 0
        for k in BAND:
            med = st.median([a[k] for a in per])
            if BAND[k][0] <= med <= BAND[k][1]:
                ok13 += 1
        cl = st.median([sent_stats([t])["分句均长"] for t in texts])
        c_ok = CL_LO <= cl <= CL_HI
        print(f"{name:>12s}{ok13:>10d}{cl:>10.2f}{'入带' if c_ok else '带外':>8s}"
              f"{ok13 + (1 if c_ok else 0):>7d}/14")

    print("\n三、内带数（13 轴，按臂中位计）vs 第 14 轴 —— 谁被这一轴分开")
    for name, dirs in ARMS.items():
        texts = arm_texts(dirs)
        per = [a for a in (axes(t) for t in texts) if a]
        ok = sum(1 for k in BAND
                 if BAND[k][0] <= st.median([a[k] for a in per]) <= BAND[k][1])
        cl = st.median([sent_stats([t])["分句均长"] for t in texts])
        print(f"  {name:>12s} 13轴 {ok:>2d}/13   分句 {cl:5.2f}   第14轴 "
              f"{'✓' if CL_LO <= cl <= CL_HI else '✗'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
