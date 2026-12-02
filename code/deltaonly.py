# -*- coding: utf-8 -*-
"""Δ 计 v2（给写手用）：固定基准，不随字数漂。

v1 的错：百分位按各自长度建 null，写手一改字数，靶就移动（e1 在 R89 里发现了这一点：
Δ 降到最低 1.012，百分位反而最高 100.0%）。

v2：null 固定取 770–900 汉字的作者窗口；字数出界直接报「长度出界」。
用法：python code/deltaonly.py <你的文件>
"""
from __future__ import annotations

import json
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
LO, HI = 770, 900
_NULL: list[float] | None = None


def _null() -> list[float]:
    global _NULL
    if _NULL is not None:
        return _NULL
    cache = json.loads((RES / "author_profile.json").read_text(encoding="utf-8"))
    vocab, mu, sd = cache["vocab"], cache["mu"], cache["sd"]
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    vals: list[float] = []
    for num in pools["heldout"]["nums"]:
        if num not in by:
            continue
        body, _ = cp.clean(by[num]["body"], num)
        buf = ""
        for p in paragraphs(body):
            buf = (buf + "\n" + p) if buf else p
            n = n_chars(buf)
            if n >= 700:
                if LO <= n <= HI:
                    vals.append(float(delta(buf, vocab, mu, sd)))
                buf = ""
    vals.sort()
    _NULL = vals
    return vals


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    cache = json.loads((RES / "author_profile.json").read_text(encoding="utf-8"))
    vocab, mu, sd = cache["vocab"], cache["mu"], cache["sd"]
    a = _null()
    med = a[len(a) // 2]
    print(f"固定基准：作者 {LO}–{HI} 汉字窗口 n={len(a)}  中位 Δ {med:.3f}  "
          f"P50 目标 ≤{med:.3f}")
    for arg in sys.argv[1:]:
        p = Path(arg)
        t = p.read_text(encoding="utf-8-sig", errors="replace")
        n = n_chars(t)
        v = float(delta(t, vocab, mu, sd))
        pc = 100.0 * sum(1 for x in a if x <= v) / len(a)
        if n < 780 or n > 880:
            print(f"{p.name}: 汉字 {n}  Δ {v:.3f}  **长度出界**（先补/删到 780–880 再测）")
            continue
        flag = "达标" if pc <= 50 else ("接近" if pc <= 65 else "偏")
        print(f"{p.name}: 汉字 {n}  Δ {v:.3f}  百分位(固定) {pc:.1f}%  {flag}")
    print("目标：Δ ≤0.738（等于作者同长窗口中位）；百分位 ≤50%。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
