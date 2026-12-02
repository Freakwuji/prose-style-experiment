# -*- coding: utf-8 -*-
"""逐维归因：一份文本的 Δ 里，哪些词贡献最大（|z| 排序）。

Δ = mean(|f_i − mu_i| / sd_i)，所以可以先看每一维的 z，再定位到具体词。
用法：python code/zdim.py <文件> [更多文件...]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

from batch import _freqs, delta                                # noqa: E402
from metrics import n_chars                                    # noqa: E402

RES = ROOT / "results"


def main() -> int:
    cache = json.loads((RES / "author_profile.json").read_text(encoding="utf-8"))
    vocab, mu, sd = cache["vocab"], cache["mu"], cache["sd"]

    for arg in sys.argv[1:]:
        p = Path(arg)
        t = p.read_text(encoding="utf-8-sig", errors="replace")
        f = _freqs(t, vocab)
        z = [(abs(f[i] - mu[i]) / sd[i], vocab[i], f[i], mu[i]) for i in range(len(vocab))]
        z.sort(reverse=True)
        d = delta(t, vocab, mu, sd)
        print(f"\n=== {p.name}  汉字 {n_chars(t)}  Δ {d:.3f}   "
              f"(z 贡献前 10 占总 |z| 和 {(sum(x[0] for x in z[:10]) / sum(x[0] for x in z)) * 100:.0f}%)")
        print(f"{'词':4s}{'z':>7s}{'本文/千':>9s}{'作者/千':>9s}{'方向':>6s}")
        for zz, w, fv, mv in z[:10]:
            print(f"{w:4s}{zz:>7.2f}{fv:>9.2f}{mv:>9.2f}{'偏多' if fv > mv else '偏少':>6s}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
