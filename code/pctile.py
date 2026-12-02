# -*- coding: utf-8 -*-
"""把任意样本放到「同长度作者窗口」的 Δ 分布里，给出百分位。

用法：python code/pctile.py <文件> [更多文件...]
每个文件自动取 [n*0.95, n*1.10] 作为窗口长度区间，用 holdout 作品切窗建 null。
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
    cache = json.loads((RES / "author_profile.json").read_text(encoding="utf-8"))
    vocab, mu, sd = cache["vocab"], cache["mu"], cache["sd"]
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}

    print(f"{'样本':24s}{'汉字':>6s}{'Δ':>7s}{'同长区间':>13s}{'null 中位':>9s}{'百分位':>8s}")
    for arg in sys.argv[1:]:
        p = Path(arg)
        t = p.read_text(encoding="utf-8-sig", errors="replace")
        n = n_chars(t)
        lo, hi = int(n * 0.95), int(n * 1.10)
        a = []
        for num in pools["heldout"]["nums"]:
            if num not in by:
                continue
            b, _ = cp.clean(by[num]["body"], num)
            a += [float(delta(w, vocab, mu, sd)) for w in chunks(b, lo, hi)]
        if not a:
            print(f"{p.name:24s}{n:>6d}  null 为空（区间 {lo}-{hi} 无窗口）")
            continue
        a.sort()
        v = float(delta(t, vocab, mu, sd))
        med = a[len(a) // 2]
        pc = 100.0 * sum(1 for x in a if x <= v) / len(a)
        print(f"{p.name:24s}{n:>6d}{v:>7.3f}{f'{lo}-{hi}':>13s}{med:>9.3f}{pc:>7.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
