# -*- coding: utf-8 -*-
"""Δ 归因探针：N10 三份的 0.836 里，有多少来自「虚词超额」。

做法（**机制探针，不产出可读文本**）：把每份当成词袋，凡是出现率超过作者水平的虚词，
按超出量删到作者水平，再量一次 Δ。语法被破坏无所谓 —— Δ 是 60 维函数词距离，只看词袋。

这一步回答：从 P83（0.836）到 P75（0.807）的那 0.03，是不是就藏在这几个虚词里。
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

from batch import delta                                      # noqa: E402
from metrics import n_chars                                  # noqa: E402

RES = ROOT / "results"
P75, P90, BAR = 0.807, 0.877, 0.885

# 作者每千字率（既定测量，见 §6.8 词表）
RATE = {
    "就": 4.049, "以": 2.904, "得": 2.177, "里": 2.283, "两": 1.801, "把": 1.859,
    "没": 3.004, "还": 2.169, "着": 5.139, "也": 3.004, "但": 2.816, "中": 6.729,
    "这": 10.843, "的": 43.099, "是": 12.895, "在": 12.584, "不": 8.729, "和": 3.937,
    "后": 3.789, "过": 3.109, "只": 2.534, "多": 2.219, "几": 1.341, "无": 1.408,
    "被": 1.411, "她": 2.76,
}


def ablate(text: str, tighten: float = 1.05) -> tuple[str, list[tuple[str, int, float]]]:
    n = n_chars(text)
    drops = []
    t = text
    for w, r in RATE.items():
        cnt = t.count(w)
        allow = r * n / 1000.0 * tighten
        if cnt > allow + 0.5:
            k = int(round(cnt - allow))
            if k <= 0:
                continue
            # 从后往前删，避免索引失效
            idx = [i for i, ch in enumerate(t) if ch == w]
            for i in reversed(idx[-k:]):
                t = t[:i] + t[i + 1:]
            drops.append((w, k, cnt / n * 1000))
    return t, drops


def main() -> int:
    cache = json.loads((RES / "author_profile.json").read_text(encoding="utf-8"))
    vocab, mu, sd = cache["vocab"], cache["mu"], cache["sd"]

    print(f"标尺：作者 P50 0.738 / P75 {P75} / P90 {P90}；现行 1a 门槛 {BAR}\n")
    for d in ("samples_r76", "samples_r71"):
        print(f"=== {d}")
        for f in sorted((d and (RES / d).glob("*.md"))):
            t = f.read_text(encoding="utf-8-sig")
            before = float(delta(t, vocab, mu, sd))
            cut, drops = ablate(t)
            after = float(delta(cut, vocab, mu, sd))
            top = "、".join(f"{w}−{k}({r:.1f}/千)" for w, k, r in drops[:5])
            print(f"  {f.name:10s} Δ {before:.3f} → {after:.3f}  ({(after - before):+.3f})"
                  f"   主要削减：{top or '无'}")
        vals_b, vals_a = [], []
        for f in sorted((RES / d).glob("*.md")):
            t = f.read_text(encoding="utf-8-sig")
            vals_b.append(float(delta(t, vocab, mu, sd)))
            vals_a.append(float(delta(ablate(t)[0], vocab, mu, sd)))
        print(f"  中位 {st.median(vals_b):.3f} → {st.median(vals_a):.3f}"
              f"   ≤P75: {sum(1 for x in vals_b if x <= P75)}/{len(vals_b)}"
              f" → {sum(1 for x in vals_a if x <= P75)}/{len(vals_a)}\n")

    print("读法：Δ 大幅下降 → 超额虚词就是那 0.03 的主要来源；几乎不动 → 缺口不在词频而在别处。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
