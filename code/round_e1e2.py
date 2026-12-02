# -*- coding: utf-8 -*-
"""下一轮实验 E1+E2：长度分层与维度分解（零生成成本，只读）。

E1 长度分层留一法基线
    问：Δ≤0.885 在 800 字量级到底能不能达到？
    做法：取与 run_batch 完全相同的参考池窗口（刘慈欣，700–1300 字），
    对每个窗口做**精确留一法**（mu/sd 用其余 n-1 个窗口），按长度分桶报 Δ。
    闭式解，O(n·k)：mu_loo = (S - x)/(n-1)，
    var_loo = (S2 - x²)/(n-1) - mu_loo²（总体标准差，与 batch.delta_profile 的 pstdev 一致）。
    若作者自己的短窗口 Δ 中位仍远低于 0.885 → 「长度」不能解释 r26 的 0/12。

E2 维度分解
    问：r26 与 r27 的 Δ 差距由哪些虚词维度造成？
    做法：逐维 |z| 贡献排序，比较 r26(12) / r27(8)。

用法：python code/round_e1e2.py
"""
import json
import statistics as st
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.stdout.reconfigure(encoding="utf-8")

import run_batch as RB  # noqa: E402
from batch import mfw_profile, n_chars  # noqa: E402

RES = RB.RES
THRESH = 0.885


def ref_windows():
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = RB.split_works(RB.SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    return RB.author_windows(pools["reference"]["nums"], by)


def freqs(text, vocab):
    """与 batch._freqs 同口径：命中字数 / n_chars。"""
    L = max(1, n_chars(text))
    cnt = {ch: 0 for ch in vocab}
    for ch in text:
        if ch in cnt:
            cnt[ch] += 1
    return np.array([cnt[ch] / L for ch in vocab], dtype=float)


def e1(wins, vocab):
    print("== E1 长度分层（精确留一法；Δ 对该参考池其余窗口）")
    print(f"   参考池窗口 n={len(wins)}；词表={len(vocab)}（与 r26 批次同口径）")
    X = np.vstack([freqs(w, vocab) for w in wins])
    n, k = X.shape
    S, S2 = X.sum(0), (X ** 2).sum(0)
    mu_loo = (S - X) / (n - 1)
    var_loo = np.maximum((S2 - X ** 2) / (n - 1) - mu_loo ** 2, 1e-18)
    sd_loo = np.sqrt(var_loo)
    z = np.abs(X - mu_loo) / sd_loo
    d = z.mean(1)
    lens = np.array([n_chars(w) for w in wins])

    q1, q3 = np.percentile(d, [25, 75])
    print(f"   全体        n={n:>4}  中位 {np.median(d):.3f}  "
          f"P25 {q1:.3f}  P75 {q3:.3f}  ≤{THRESH}: {(d <= THRESH).sum()}/{n}")
    for label, m in (("≤830", lens <= 830), ("831–1100", (lens > 830) & (lens <= 1100)),
                     (">1100", lens > 1100)):
        if not m.any():
            continue
        v = d[m]
        print(f"   {label:<10} n={m.sum():>4}  中位 {np.median(v):.3f}  "
              f"最小 {v.min():.3f}  最大 {v.max():.3f}  "
              f"≤{THRESH}: {(v <= THRESH).sum()}/{m.sum()}")
    return d, mu_loo, sd_loo


def load_arm(name):
    d = RES / name
    out = {}
    for p in sorted(d.glob("*.md")) + sorted(d.glob("*.txt")):
        t = p.read_text(encoding="utf-8", errors="replace")
        if n_chars(t) >= 300:
            out[p.stem] = t
    return out


def e2(vocab, X, arms):
    mu, sd = X.mean(0), X.std(0, ddof=0)
    sd = np.where(sd == 0, 1e-9, sd)
    print("\n== E2 维度分解（逐维 |z| 均值，前 12 维）")
    for name, samples in arms:
        zz = np.vstack([np.abs(freqs(t, vocab) - mu) / sd for t in samples.values()])
        z = zz.mean(0)
        order = np.argsort(-z)[:12]
        parts = " ".join(f"{vocab[i]}:{z[i]:.2f}" for i in order)
        print(f"   {name:<20} Δ={z.mean():.3f}  {parts}")


def main() -> int:
    wins = ref_windows()
    vocab = mfw_profile(wins, 60)
    d, _, _ = e1(wins, vocab)
    X = np.vstack([freqs(w, vocab) for w in wins])
    arms = {}
    for name in ("samples_r26", "samples_r27"):
        arms[name] = load_arm(name)
    e2(vocab, X, [(f"{k}（{len(v)} 份）", v) for k, v in arms.items()])
    return 0


if __name__ == "__main__":
    sys.exit(main())
