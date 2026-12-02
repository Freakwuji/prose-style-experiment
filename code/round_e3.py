# -*- coding: utf-8 -*-
"""E3：单维剔除（leave-one-dim-out）+ 逗号密度对照。

问：r26 的 Δ 是不是被「，」这一维单独顶上去的？剔掉它还剩多少？
并给出参考池 / r26 / r27 的「逗号每句数」与「句号每句数」，量化差异。

用法：python code\round_e3.py
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.stdout.reconfigure(encoding="utf-8")

import run_batch as RB  # noqa: E402
from batch import mfw_profile, n_chars  # noqa: E402
from metrics import sentences  # noqa: E402

RES = RB.RES
THRESH = 0.885


def ref_windows():
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = RB.split_works(RB.SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    return RB.author_windows(pools["reference"]["nums"], by)


def freqs(text, vocab):
    L = max(1, n_chars(text))
    cnt = {ch: 0 for ch in vocab}
    for ch in text:
        if ch in cnt:
            cnt[ch] += 1
    return np.array([cnt[ch] / L for ch in vocab], dtype=float)


def load_arm(name):
    d = RES / name
    return {p.stem: p.read_text(encoding="utf-8", errors="replace")
            for p in sorted(d.glob("*.md")) + sorted(d.glob("*.txt"))
            if n_chars(p.read_text(encoding="utf-8", errors="replace")) >= 300}


def density(texts):
    """每句的逗号数与句号数（均值±中位）。"""
    com, per = [], []
    for t in texts:
        n = len(sentences(t))
        if n == 0:
            continue
        com.append(t.count("，") / n)
        per.append(t.count("。") / n)
    return com, per


def main() -> int:
    wins = ref_windows()
    vocab = mfw_profile(wins, 60)
    X = np.vstack([freqs(w, vocab) for w in wins])
    mu, sd = X.mean(0), X.std(0, ddof=0)
    sd = np.where(sd == 0, 1e-9, sd)
    arms = {"samples_r26": load_arm("samples_r26"), "samples_r27": load_arm("samples_r27")}

    print("== E3 单维剔除（剔除该维后 Δ 的均值）")
    print(f"   阈值 {THRESH}；参考池窗口 n={len(wins)}")
    for name, s in arms.items():
        Z = np.vstack([np.abs(freqs(t, vocab) - mu) / sd for t in s.values()])
        base = Z.mean()
        print(f"\n   {name}（{len(s)} 份）  全维 Δ={base:.3f}")
        for ch in ("，", "。", "的", "里", "没", "上", "两"):
            if ch not in vocab:
                continue
            i = vocab.index(ch)
            rest = np.delete(Z, i, axis=1).mean()
            print(f"      剔除「{ch}」→ Δ={rest:.3f}   （降 {base - rest:+.3f}；"
                  f"t{'' if rest <= THRESH else '✗'}）")

    print("\n== 句内标点密度（每句标点数，均值/中位）")
    for label, texts in (("参考池", wins),) + tuple((k, list(v.values())) for k, v in arms.items()):
        com, per = density(texts)
        print(f"   {label:<12} n={len(com):>4}  逗号 {np.mean(com):.2f}/{np.median(com):.2f}"
              f"   句号 {np.mean(per):.2f}/{np.median(per):.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
