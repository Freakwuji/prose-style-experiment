# -*- coding: utf-8 -*-
"""人评诊断用的四个「翻译腔」指标，做人类带 vs 各臂对比。

指标（全部每千字，越高越偏离）：
  post_sim  后置比喻「V/形 + 得 + 像/跟/仿佛」—— 英语 It was cold, like...
  caus      使动词（使/使得/让/令/叫）
  ba        「把」字句
  echo      相邻两句共享实词的比例（%），衡量「回声」，人类反而更高
  cv        句长变异系数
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
STOP = set("的了着过是在和就都也还又这那有一个不没很更最他她它我你")


def metrics(t: str) -> dict[str, float]:
    t = re.sub(r"\s", "", t)
    n = len(t) or 1
    ss = [s for s in SENT.split(t) if s]
    per = lambda p: len(re.findall(p, t)) * 1000 / n          # noqa: E731
    words = [set(w for w in re.findall(r"[\u4e00-\u9fa5]{2}", s) if not (set(w) & STOP)) for s in ss]
    rep = sum(1 for i in range(len(words) - 1) if words[i] & words[i + 1])
    L = [len(re.sub(r"[“”]", "", s)) for s in ss] or [0]
    return {
        "post_sim": per(r"得(?:像|跟|仿佛|如同|似)"),
        "caus": per(r"使(?:得)?|让|令|叫"),
        "ba": per(r"把"),
        "echo": 100 * rep / max(len(words) - 1, 1),
        "cv": st.pstdev(L) / max(st.mean(L), 1e-9),
    }


def human_pool(n_want: int = 200) -> list[dict[str, float]]:
    raw = CORPUS.read_text(encoding="utf-8", errors="replace")
    out, i = [], 0
    while len(out) < n_want and i < len(raw) - 1000:
        c = raw[i:i + 1000]
        i += 400
        if len(re.findall(r"[\u4e00-\u9fa5]", c)) < 820 or c.count("\n") < 3:
            continue
        r = metrics(c)
        if r:
            out.append(r)
    return out


def pct(v: list[float], p: float) -> float:
    s = sorted(v)
    k = (len(s) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def main() -> int:
    H = human_pool()
    med = {k: pct([h[k] for h in H], 0.5) for k in H[0]}
    lo = {k: pct([h[k] for h in H], 0.1) for k in H[0]}
    hi = {k: pct([h[k] for h in H], 0.9) for k in H[0]}

    arms = {}
    for label, path in (
        ("E s1", ROOT / "results/samples_r7/s1e.md"),
        ("N2 s1", ROOT / "results/samples_r23/s1n2.md"),
        ("N3 s1", ROOT / "results/samples_r24/s1n3.md"),
        ("N3 s2", ROOT / "results/samples_r24/s2n3.md"),
    ):
        if path.exists():
            arms[label] = metrics(path.read_text(encoding="utf-8"))

    keys = list(med)
    print(f"人类 {len(H)} 窗口")
    print(f"{'指标':<10}{'P10':>7}{'中位':>7}{'P90':>7}" + "".join(f"{a:>9}" for a in arms))
    for k in keys:
        line = f"{k:<10}{lo[k]:>7.2f}{med[k]:>7.2f}{hi[k]:>7.2f}"
        for a in arms:
            v = arms[a][k]
            flag = "" if lo[k] <= v <= hi[k] else "!"
            line += f"{v:>8.2f}{flag}"
        print(line)
    print("\n! = 出带")
    return 0


if __name__ == "__main__":
    sys.exit(main())
