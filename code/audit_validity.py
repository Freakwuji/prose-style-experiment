# -*- coding: utf-8 -*-
"""仪器效度：这把尺子到底能不能认出「同一个作者」？

背景：审计 D 发现，别的中文作者（7 位网文作者）到刘慈欣参考池的中位距离
0.758，而刘慈欣自己的留出窗口是 0.750 —— 两者几乎一样。若属实，
则「D作者」测的不是「像不像刘慈欣」，而是「像不像人写的中国小说」。

本脚本做两件事（真判别任务，不只是比中位数）：

1. 八作者最近重心分类：每位作者用一半窗口建重心，另一半做测试，
   用同一 60 变量 Delta 归类。正确率显著高于 1/8=12.5% → 尺子有作者分辨力。
2. 两两 AUC：刘慈欣窗口 vs 每位网文作者窗口，用 60 变量 Delta；
   以及只用句长 CV 的对照。

用法：python code/audit_validity.py
"""
from __future__ import annotations

import glob
import json
import random
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from batch import delta, delta_profile, mfw_profile          # noqa: E402
from metrics import n_chars                                  # noqa: E402
from variance_metrics import var_dims                        # noqa: E402
from run_batch import author_windows                         # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
random.seed(20261130)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def windows_of(text: str, lo=900, hi=1200, cap=120):
    """按空行切段，累积到 900-1200 字为一个窗口。"""
    out, buf = [], ""
    for p in (x.strip() for x in text.splitlines()):
        if not p:
            continue
        buf = (buf + "\n" + p) if buf else p
        if n_chars(buf) >= lo:
            if n_chars(buf) <= hi:
                out.append(buf)
            buf = ""
            if len(out) >= cap:
                break
    return out


def auc(pos, neg):
    """P(pos<neg)，距离小者为其本人的方向，故取「正样本更小」的概率。"""
    if not pos or not neg:
        return float("nan")
    s = 0.0
    for a in pos:
        for b in neg:
            s += 1.0 if a < b else (0.5 if a == b else 0.0)
    return s / (len(pos) * len(neg))


def main():
    print("=" * 88)
    print("仪器效度：60 变量 Delta 能否认出同一作者（900-1200 字窗口）")
    print("=" * 88)

    # 语料：刘慈欣 + 7 位网文作者
    allp = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    from corpus_pools import clean
    lc = []
    for num in allp["pools"]["reference"]["nums"]:
        body, _ = clean(by[num]["body"], num)
        lc.extend(windows_of(body, cap=200))
    authors = {"刘慈欣": lc}
    for p in sorted(glob.glob(str(ROOT / "data/corpora/webnovels/*.txt"))):
        t = Path(p).read_text(encoding="utf-8", errors="replace")
        name = Path(p).stem
        w = windows_of(t, cap=120)
        if len(w) >= 60:
            authors[name] = w
    print("作者与窗口数：" + "，".join(f"{k} {len(v)}" for k, v in authors.items()))

    names = list(authors)
    # 每作者：一半建重心，一半测试
    ref, test = {}, {}
    for nm in names:
        w = authors[nm][:]
        random.shuffle(w)
        half = max(20, len(w) // 2)
        ref[nm], test[nm] = w[:half], w[half:half + 30]

    vocab = mfw_profile([x for nm in names for x in ref[nm]], 60)
    prof = {nm: delta_profile(ref[nm], vocab) for nm in names}

    print("\n" + "-" * 88)
    print("1. 八作者最近重心分类（60 变量 Delta，按每位作者自己的 z 化参数）")
    print("-" * 88)
    hit = tot = 0
    conf = {nm: {} for nm in names}
    for nm in names:
        for t in test[nm]:
            ds = {o: delta(t, vocab, *prof[o]) for o in names}
            pred = min(ds, key=ds.get)
            conf[nm][pred] = conf[nm].get(pred, 0) + 1
            hit += pred == nm
            tot += 1
    print(f"  总正确率 {hit}/{tot} = {hit / tot:.1%}（随机 1/{len(names)} = {1 / len(names):.1%}）")
    print("  各作者召回：" + "  ".join(
        f"{nm}: {conf[nm].get(nm, 0)}/{len(test[nm])}" for nm in names))

    # 同一重心但统一 z 化（作者推荐做法：用全局 mu/sd 而非每人自己的）
    gmu, gsd = delta_profile([x for nm in names for x in ref[nm]], vocab)
    hit2 = tot2 = 0
    for nm in names:
        for t in test[nm]:
            ds = {o: delta(t, vocab, gmu, gsd) for o in names}
            pred = min(ds, key=ds.get)
            hit2 += pred == nm
            tot2 += 1
            # 注意：全局 z 化时各作者重心仍是各自的 mu，见下
    print(f"  统一 z 化参数下的正确率 {hit2}/{tot2} = {hit2 / tot2:.1%}")

    print("\n" + "-" * 88)
    print("2. 两两 AUC：刘慈欣 vs 每位网文作者（60 变量 Delta，对刘慈欣参考池）")
    print("-" * 88)
    lc_mu, lc_sd = delta_profile(ref["刘慈欣"], vocab)
    for nm in names[1:]:
        pos = [delta(t, vocab, lc_mu, lc_sd) for t in test["刘慈欣"]]
        neg = [delta(t, vocab, lc_mu, lc_sd) for t in test[nm]]
        a = auc(pos, neg)
        cv_p = [var_dims(t)["句长CV"] for t in test["刘慈欣"]]
        cv_n = [var_dims(t)["句长CV"] for t in test[nm]]
        a2 = auc(cv_p, cv_n)
        print(f"  {nm:<12} Delta AUC {a:.3f}（中位 {st.median(pos):.3f} vs {st.median(neg):.3f}）"
              f"  | 句长CV AUC {a2:.3f}（{st.median(cv_p):.3f} vs {st.median(cv_n):.3f}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
