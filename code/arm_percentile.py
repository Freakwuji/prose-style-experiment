# -*- coding: utf-8 -*-
"""全部臂在「作者自身同长窗口 Δ 分布」上的百分位重标尺。

作者 holdout（780–900 汉字）n=517：
  P05 0.593 / P25 0.674 / 中位 0.738 / P75 0.807 / P90 0.877 / P95 0.924 / 最大 1.082
可见现行 1a 门槛 0.885 ≈ 作者自身 P90 —— 即「作者的文本有 10% 会被这个门槛判不合格」。
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import corpus_pools as cp                                    # noqa: E402
from batch import delta                                      # noqa: E402
from metrics import n_chars, paragraphs                      # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402

RES = ROOT / "results"
ARMS = [
    ("r26", "samples_r26", "N4"),
    ("r36+r38", "samples_r36", "N6"),
    ("r36+r38", "samples_r38", "N6"),
    ("r39", "samples_r39", "N6盲写"),
    ("r41", "samples_r41", "N6规则盲写"),
    ("r46", "samples_r46", "N7"),
    ("r51", "samples_r51", "N7"),
    ("r58", "samples_r58", "N8"),
    ("r71", "samples_r71", "N9"),
    ("r76", "samples_r76", "N10"),
]


def win_chunks(body: str, lo: int = 780, hi: int = 900) -> list[str]:
    out, buf = [], ""
    for p in paragraphs(body):
        buf = (buf + "\n" + p) if buf else p
        n = n_chars(buf)
        if n >= lo:
            if n <= hi:
                out.append(buf)
            buf = ""
    return out


def main() -> int:
    cache = json.loads((RES / "author_profile.json").read_text(encoding="utf-8"))
    vocab, mu, sd = cache["vocab"], cache["mu"], cache["sd"]
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}

    auth = []
    for num in pools["heldout"]["nums"]:
        if num not in by:
            continue
        body, _ = cp.clean(by[num]["body"], num)
        auth += [float(delta(w, vocab, mu, sd)) for w in win_chunks(body)]
    auth.sort()
    n = len(auth)

    def pct(v):
        return 100.0 * sum(1 for x in auth if x <= v) / n

    def q(f):
        return auth[min(n - 1, int(n * f))]

    P75, P90 = q(.75), q(.90)
    print(f"作者 holdout 同长窗口 n={n}：P25 {q(.25):.3f} 中位 {q(.50):.3f} "
          f"P75 {P75:.3f} P90 {P90:.3f} P95 {q(.95):.3f}")
    print(f"现行 1a 门槛 0.885 ≈ 作者 P{pct(0.885):.0f}；作者自身有 {100 * (1 - pct(0.885) / 100):.0f}% "
          f"的窗口会超过 0.885")
    print()

    rows = []
    for arm, d, label in ARMS:
        ds = []
        for f in sorted((RES / d).glob("*.md")):
            t = f.read_text(encoding="utf-8-sig")
            ds.append(float(delta(t, vocab, mu, sd)))
        if ds:
            rows.append((label, d, ds))

    print(f"{'臂':14s}{'n':>3s}{'Δ中位':>8s}{'百分位中位':>10s}{'≤0.885':>8s}{'≤P90':>7s}{'≤P75':>7s}")
    for label, d, ds in rows:
        med = st.median(ds)
        print(f"{label:14s}{len(ds):>3d}{med:>8.3f}{pct(med):>9.1f}%"
              f"{sum(1 for x in ds if x <= 0.885):>5d}/{len(ds)}"
              f"{sum(1 for x in ds if x <= P90):>5d}/{len(ds)}"
              f"{sum(1 for x in ds if x <= P75):>5d}/{len(ds)}")

    print("\n读法：≤P90 与 ≤P75 两列是关键。"
          "\n  现行 1a 用 0.885（≈P90），因此「达标」只等于「不低于作者最差的十分之一」；"
          "\n  ≤P75 才是「落在作者中间一半之外不远」。看这两列，各臂几乎全灭——这才是真实位置。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
