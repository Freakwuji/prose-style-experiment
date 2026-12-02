# -*- coding: utf-8 -*-
"""Δ 计（给写手用）：只报 Δ 与同长度作者分布中的百分位。

用法：python code/deltaonly.py <你的文件>
告诉写手：百分位越低越近；目标 ≤50%。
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
_CACHE: dict = {}


def chunks(body: str, lo: int, hi: int) -> list[str]:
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
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    cache = json.loads((RES / "author_profile.json").read_text(encoding="utf-8"))
    vocab, mu, sd = cache["vocab"], cache["mu"], cache["sd"]
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}

    for arg in sys.argv[1:]:
        p = Path(arg)
        t = p.read_text(encoding="utf-8-sig", errors="replace")
        n = n_chars(t)
        lo, hi = int(n * 0.95), int(n * 1.10)
        key = (lo, hi)
        if key not in _CACHE:
            a = []
            for num in pools["heldout"]["nums"]:
                if num not in by:
                    continue
                b, _ = cp.clean(by[num]["body"], num)
                a += [float(delta(w, vocab, mu, sd)) for w in chunks(b, lo, hi)]
            a.sort()
            _CACHE[key] = a
        a = _CACHE[key]
        v = float(delta(t, vocab, mu, sd))
        if not a:
            print(f"{p.name}: 汉字 {n}  Δ {v:.3f}（无同长参照）")
            continue
        pc = 100.0 * sum(1 for x in a if x <= v) / len(a)
        flag = "达标" if pc <= 50 else ("接近" if pc <= 65 else "偏")
        print(f"{p.name}: 汉字 {n}  Δ {v:.3f}  百分位 {pc:.1f}%  {flag}")
        print("  目标：百分位 ≤50%（与作者自己的中位窗口相当）。"
              " 百分位越低越近，超过 80% 就要大改。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
