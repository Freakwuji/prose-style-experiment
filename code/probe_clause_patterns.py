# -*- coding: utf-8 -*-
"""人评第二轮点出的四类「句式病」，量化到人类带。

用户（人类评者）原话归纳：
  ① 修饰后置：「硬得像一粒砂」「这句话他说得平稳」——V/形 + 得 + 补语
  ② 顶针复用：「湿斑，斑的边缘发软」「晾透，晾透的地方翘起边」——句末词在下一句句首复现
  ③ 单字动词短句：「沉」「爬」「堆」——极短分句承担主要动作
  ④ 动作串：一长串独立动作分句，彼此关联弱（用"短分句密度"近似）

指标（每千字，除注明）：
  de_comp   得 + 补语（不含 得像/得跟/得仿佛）
  ana       顶针：句末两字 == 下句首两字
  frag      逗号级分句长度 ≤3 字的占比（%）
  clause    每个句号句里的逗号级分句数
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
CJK = re.compile(r"[\u4e00-\u9fa5]")


def metrics(t: str) -> dict[str, float]:
    t = re.sub(r"\s", "", t)
    n = len(t) or 1
    ss = [s for s in SENT.split(t) if s]
    de = len(re.findall(r"得(?!像|跟|仿佛|如同|似)", t)) * 1000 / n
    ana = 0
    for a, b in zip(ss, ss[1:]):
        ea = re.sub(r"[^一-龥]", "", a)[-2:]
        sb = re.sub(r"[^一-龥]", "", b)[:2]
        if len(ea) == 2 and ea == sb:
            ana += 1
    ana = ana * 1000 / n
    cl = [c for c in CLAUSE.findall(t) if CJK.search(c)]
    frag = 100 * sum(1 for c in cl if len(c) <= 3) / max(len(cl), 1)
    per_sent = len(cl) / max(len(ss), 1)
    return {"de_comp": de, "ana": ana, "frag%": frag, "clause/句": per_sent}


def human_pool(n_want: int = 200):
    raw = CORPUS.read_text(encoding="utf-8", errors="replace")
    out, i = [], 0
    while len(out) < n_want and i < len(raw) - 1000:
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
    H = human_pool()
    lo = {k: pct([h[k] for h in H], .1) for k in H[0]}
    md = {k: pct([h[k] for h in H], .5) for k in H[0]}
    hi = {k: pct([h[k] for h in H], .9) for k in H[0]}
    arms = {}
    for label, rel in (
        ("E s1", "results/samples_r7/s1e.md"),
        ("N2 s1", "results/samples_r23/s1n2.md"),
        ("N3 s1", "results/samples_r24/s1n3.md"),
        ("N3 s2", "results/samples_r24/s2n3.md"),
    ):
        p = ROOT / rel
        if p.exists():
            arms[label] = metrics(p.read_text(encoding="utf-8"))
    print(f"人类 {len(H)} 窗口")
    print(f"{'指标':<10}{'P10':>7}{'中位':>7}{'P90':>7}" + "".join(f"{a:>9}" for a in arms))
    for k in md:
        line = f"{k:<10}{lo[k]:>7.2f}{md[k]:>7.2f}{hi[k]:>7.2f}"
        for a in arms:
            v = arms[a][k]
            line += f"{v:>8.2f}" + ("" if lo[k] <= v <= hi[k] else "!")
        print(line)
    print("\n! = 出带")
    return 0


if __name__ == "__main__":
    sys.exit(main())
