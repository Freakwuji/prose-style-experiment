# -*- coding: utf-8 -*-
"""「0.836 到底有多远」——把臂的 Δ 放回作者自己的 Δ 分布里。

做法：把作者的 **holdout 作品**切成与我样本同长度（780–900 汉字）的窗口，
每个窗口对它自己的参考池画像算 Δ —— 得到「真作者在同体量下的 Δ 分布」。
然后看 N9 / N10 的每一份落在第几百分位。

这一步替代了此前含糊的「作者 0.750」：那个数是 700–1300 窗口的中位，
与 800 字的样本不同量级，不能直接比（§6.8）。这里做同量级对照。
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


def win_chunks(body: str, lo: int = 780, hi: int = 900) -> list[str]:
    """按段累积到 ≥lo，且落在 [lo, hi] 内才算一个窗口（与我样本同长度）。"""
    out, buf = [], ""
    for p in paragraphs(body):
        buf = (buf + "\n" + p) if buf else p
        n = n_chars(buf)
        if n >= lo:
            if n <= hi:
                out.append(buf)
            buf = ""
    return out


def pct(sorted_vals: list[float], v: float) -> float:
    return 100.0 * sum(1 for x in sorted_vals if x <= v) / len(sorted_vals)


def main() -> int:
    cache = json.loads((RES / "author_profile.json").read_text(encoding="utf-8"))
    vocab, mu, sd = cache["vocab"], cache["mu"], cache["sd"]
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]

    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}

    auth: list[float] = []
    for num in pools["heldout"]["nums"]:
        if num not in by:
            continue
        body, _ = cp.clean(by[num]["body"], num)
        for w in win_chunks(body):
            auth.append(float(delta(w, vocab, mu, sd)))
    if not auth:
        print("holdout 窗口为空")
        return 1
    auth.sort()

    def q(f):
        return auth[min(len(auth) - 1, int(len(auth) * f))]

    print(f"作者 holdout 窗口（780–900 汉字）n={len(auth)}")
    print(f"  P05 {q(.05):.3f}  P25 {q(.25):.3f}  中位 {st.median(auth):.3f}"
          f"  P75 {q(.75):.3f}  P90 {q(.90):.3f}  P95 {q(.95):.3f}  最大 {auth[-1]:.3f}")

    print("\n把各臂样本放进这个分布：")
    print(f"{'样本':22s}{'汉字':>6s}{'Delta':>8s}{'百分位':>9s}")
    for d in ("samples_r71", "samples_r76"):
        for f in sorted((RES / d).glob("*.md")):
            t = f.read_text(encoding="utf-8-sig")
            n = n_chars(t)
            v = float(delta(t, vocab, mu, sd))
            print(f"{d + '/' + f.name:22s}{n:>6d}{v:>8.3f}{pct(auth, v):>8.1f}%")

    print(f"\n读法：百分位 = 作者自己有多少比例的同长窗口比这份更「远」。")
    print(f"  ≤50% → 比作者的中位窗口还像；≤95% → 落在作者自身波动之内。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
