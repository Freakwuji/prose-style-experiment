# -*- coding: utf-8 -*-
"""R9：句内层第一次测量（纯描述，零 API）。

真人（excerpts_r27b/*_0 + *_1，24 段）vs 伪作（*_3，r27·t，24 段但仅 4 份独立）。
指标全部在**句内**层，现行 13 轴里没有：虚词密度、平均分句长、逗号密度、二字组重复率、
标点谱、单句长度分布。按 |log2(真人/伪作)| 排序全报，不挑。

用法：python code/intra_r32.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402

SRC = ROOT / "results" / "excerpts_r27b"
FUNC = "的了着是也而但就又再还只把被从对向于与及以为之其这那他她它我你们"
PUNCT = {"逗号": "，", "句号": "。", "分号": "；", "破折号": "——", "省略号": "……",
         "问号": "？", "感叹号": "！", "顿号": "、"}


def feats(t: str) -> dict:
    t = t.replace("\r\n", "\n")
    n = len(G.CJK.findall(t)) or 1
    sents = [s for s in G.SENT.split(t) if s.strip()]
    ns = len(sents) or 1
    # 分句：按所有停顿标点切
    clauses = [c for c in G.CJK.split(t) if c.strip()] if hasattr(G, "CJK") else [t]
    import re
    clauses = [c for c in re.split(r"[，。；：、！？…—\n]", t) if c.strip()]
    cl = [len(G.CJK.findall(c)) for c in clauses if G.CJK.findall(c)]
    # 二字组
    cjk = "".join(G.CJK.findall(t))
    big = [cjk[i:i + 2] for i in range(len(cjk) - 1)]
    sl = sorted(len(G.CJK.findall(s)) for s in sents) or [0]
    p = lambda q: sl[min(int(len(sl) * q), len(sl) - 1)]
    out = {
        "虚词%": 100 * sum(t.count(c) for c in FUNC) / n,
        "平均分句长": (sum(cl) / len(cl)) if cl else 0,
        "逗号密度": t.count("，") / ns,
        "逗号/句号": t.count("，") / max(t.count("。"), 1),
        "二字组重复率": (len(big) / max(len(set(big)), 1)) if big else 0,
        "单句P10": p(.10), "单句P50": p(.50), "单句P90": p(.90),
        "单句IQR": p(.75) - p(.25),
    }
    for k, ch in PUNCT.items():
        out[f"{k}/千字"] = 1000 * t.count(ch) / n
    return out


def mwu(a: list[float], b: list[float]) -> float:
    """Mann-Whitney U 双侧正态近似（含并列修正）。"""
    from math import sqrt
    n1, n2 = len(a), len(b)
    allv = sorted([(v, 0) for v in a] + [(v, 1) for v in b])
    ranks: dict[float, float] = {}
    i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        r = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks.setdefault(allv[k][0], r)
        i = j + 1
    r1 = sum(ranks[v] for v in a)
    u = r1 - n1 * (n1 + 1) / 2
    mu = n1 * n2 / 2
    sd = sqrt(n1 * n2 * (n1 + n2 + 1) / 12) or 1
    z = (u - mu) / sd
    # 正态双尾
    from math import erf
    return 2 * (1 - 0.5 * (1 + erf(abs(z) / 2 ** .5)))


def med(x: list[float]) -> float:
    s = sorted(x)
    return s[len(s) // 2] if s else 0.0


def main() -> int:
    real, fake = [], []
    for qn in range(1, 13):
        for idx, bag in (("0", real), ("1", real), ("3", fake)):
            p = SRC / f"r27b_q{qn:02d}_{idx}.md"
            bag.append(feats(p.read_text(encoding="utf-8")))
    keys = list(real[0])
    rows = []
    for k in keys:
        a = [r[k] for r in real]
        b = [f[k] for f in fake]
        ma, mb = med(a), med(b)
        ratio = (ma + 1e-9) / (mb + 1e-9)
        import math
        rows.append((k, ma, mb, ratio, abs(math.log2(max(ratio, 1e-9))), mwu(a, b)))
    rows.sort(key=lambda r: -r[4])
    print(f"真人 n={len(real)}（独立 24 段）｜伪作 n={len(fake)}（仅 4 份独立素材轮转）\n")
    print(f"{'指标':<14}{'真人中位':>10}{'伪作中位':>10}{'真人/伪作':>11}{'|log2|':>9}{'MWU p':>9}")
    for k, ma, mb, ratio, lg, p in rows:
        print(f"{k:<14}{ma:>10.2f}{mb:>10.2f}{ratio:>11.2f}{lg:>9.2f}{p:>9.4f}")
    strong = [r for r in rows if r[4] >= 1 and r[5] < .01]
    print(f"\n强分离（|log2|≥1 且 p<0.01）：{len(strong)} 根")
    for k, ma, mb, ratio, lg, p in strong:
        print(f"  {k}: 真人 {ma:.2f} vs 伪作 {mb:.2f}（{ratio:.2f}×），p={p:.4f}")
    print("\n⚠ 伪作 24 段只来自 4 份独立素材 ⇒ p 值被高估（伪作侧重复样本被当成独立观测）。")
    print("⚠ 分离 ≠ 因果。要判因果须做操纵实验（把伪作该指标改成真人值再判）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
