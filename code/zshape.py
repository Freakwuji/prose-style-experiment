# -*- coding: utf-8 -*-
"""|z| 分布形状：Δ 落带不等于像，还要看「偏离的形状」（§31.3 的仪器化）。

作者自己的窗口是这样偏的：多数维在 0.3–1.2σ，少数维突出。
一个朝均值优配出来的文本会反过来：**绝大多数维贴均值、个别维突出到 3–5σ**
（R95 里 s3b 就是「而」4.80σ、其余全贴）。

本脚本报四个形状量，并把它们放进作者窗口分布里给百分位：
    max_z        最大 |z|
    lt05_share   |z| < 0.5 的维占 60 维的比例（贴均值的比例）
    top10_share  前 10 大 |z| 占总 |z| 和的比例
    z_median     60 维 |z| 的中位

用法：python code/zshape.py <文件> [更多文件...]
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import corpus_pools as cp                                     # noqa: E402
from batch import _freqs, delta                               # noqa: E402
from metrics import n_chars, paragraphs                       # noqa: E402
from split_liucixin import SRC, split_works                   # noqa: E402

RES = ROOT / "results"
LO, HI = 780, 900


def stats_of(f, mu, sd) -> dict:
    z = [abs(f[i] - mu[i]) / sd[i] for i in range(len(mu))]
    tot = sum(z)
    return {
        "max_z": max(z),
        "lt05": sum(1 for x in z if x < 0.5) / len(z),
        "top10": sum(sorted(z, reverse=True)[:10]) / tot if tot else 0.0,
        "z_med": st.median(z),
    }


def pctl(vals: list[float], v: float) -> float:
    return 100.0 * sum(1 for x in vals if x <= v) / len(vals)


def main() -> int:
    cache = json.loads((RES / "author_profile.json").read_text(encoding="utf-8"))
    vocab, mu, sd = cache["vocab"], cache["mu"], cache["sd"]
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}

    ref = {k: [] for k in ("max_z", "lt05", "top10", "z_med")}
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
                    s = stats_of(_freqs(buf, vocab), mu, sd)
                    for k in ref:
                        ref[k].append(s[k])
                buf = ""

    print(f"作者同长窗口 n={len(ref['max_z'])}（{LO}–{HI} 汉字）")
    print(f"{'形状量':12s}{'作者 P25':>9s}{'中位':>8s}{'P75':>8s}{'P05':>8s}{'P95':>8s}")
    for k, cn in (("max_z", "最大|z|"), ("lt05", "|z|<0.5占比"),
                  ("top10", "前10占比"), ("z_med", "|z|中位")):
        v = sorted(ref[k])
        def q(f):
            i = int(f * (len(v) - 1))
            return v[i]
        print(f"{cn:12s}{q(.25):>9.2f}{q(.5):>8.2f}{q(.75):>8.2f}{q(.05):>8.2f}{q(.95):>8.2f}")

    for arg in sys.argv[1:]:
        p = Path(arg)
        t = p.read_text(encoding="utf-8-sig", errors="replace")
        s = stats_of(_freqs(t, vocab), mu, sd)
        d = delta(t, vocab, mu, sd)
        print(f"\n=== {p.name}  汉字 {n_chars(t)}  Δ {d:.3f}")
        for k, cn in (("max_z", "最大|z|"), ("lt05", "|z|<0.5占比"),
                      ("top10", "前10占比"), ("z_med", "|z|中位")):
            print(f"  {cn:12s}{s[k]:8.2f}  作者百分位 {pctl(ref[k], s[k]):5.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
