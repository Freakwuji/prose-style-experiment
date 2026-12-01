# -*- coding: utf-8 -*-
"""同体裁人类作者负对照：何夕 × 刘慈欣。

此前唯一的人类对照是异体裁网文。本脚本补上同体裁（中文科幻短篇）的第二位作者：

1. 何夕窗口到刘慈欣参考池的 D 分布（对照：刘慈欣留出 0.764、网文中位 0.825、AI 样本 1.130）
2. 两两 AUC：何夕 vs 刘慈欣
3. 九作者最近重心分类（刘慈欣 / 何夕 / 七位网文）
4. 偏离方向：何夕、网文、AI 三者的 (样本 − 刘慈欣) 的 60 维 z 向量夹角
5. 关键绝对量对照（句长中位/CV、的/千字、宽顶针、顶针、不是X是Y、对话占比、MATTR、段数）

只读，零生成。用法：python code/audit_peers.py
"""
from __future__ import annotations

import glob
import json
import math
import random
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from batch import _freqs, delta_profile, mfw_profile, wide_anad       # noqa: E402
from metrics import n_chars                                           # noqa: E402
from narrative_dims import narr_dims                                  # noqa: E402
from repetition_probe import profile as rp                            # noqa: E402
from variance_metrics import var_dims                                 # noqa: E402
from run_batch import author_windows                                  # noqa: E402
from split_liucixin import SRC, split_works                           # noqa: E402
from corpus_pools import clean                                        # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
PEER = ROOT / "作品" / "何夕科幻小说合集（TXT）"
random.seed(20261130)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def read_any(p: Path) -> str:
    b = p.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk", "utf-16"):
        try:
            t = b.decode(enc)
            if t.count("\ufffd") < 10:
                return t
        except Exception:
            continue
    return b.decode("gb18030", errors="replace")


def windows_of(text: str, lo=900, hi=1200, cap=400):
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


def zvec(t, vocab, mu, sd):
    f = _freqs(t, vocab)
    return [(f[i] - mu[i]) / sd[i] for i in range(len(vocab))]


def cos(a, b):
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else float("nan")


def auc(pos, neg):
    s = 0.0
    for a in pos:
        for b in neg:
            s += 1.0 if a < b else (0.5 if a == b else 0.0)
    return s / (len(pos) * len(neg))


def main():
    print("=" * 88)
    print("同体裁负对照：何夕 × 刘慈欣")
    print("=" * 88)

    allp = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    lc_ref, lc_held = [], []
    for num in allp["pools"]["reference"]["nums"]:
        body, _ = clean(by[num]["body"], num)
        lc_ref.extend(windows_of(body))
    for num in allp.get("hold_out_nums", []):
        body, _ = clean(by[num]["body"], num)
        lc_held.extend(windows_of(body))

    files = sorted(PEER.glob("*.txt"))
    # 去重：合集里 1.txt–11.txt 与带年份的篇名重复，按 12-gram 包含率去重
    import re as _re

    def _grams(s, n=12):
        s = _re.sub(r"[^\u4e00-\u9fff]", "", s)
        return {s[i:i + n] for i in range(len(s) - n + 1)}

    kept, seen = [], []
    for p in files:
        g = _grams(read_any(p))
        if not g:
            continue
        if any(len(g & s) / len(g) > 0.6 or len(g & s) / len(s) > 0.6 for s in seen):
            continue
        kept.append(p)
        seen.append(g)
    dropped = len(files) - len(kept)
    hx = []
    for p in kept:
        hx.extend(windows_of(read_any(p)))
    hx = list(dict.fromkeys(hx))
    print(f"何夕：{len(files)} 个文件（去重后 {len(kept)}，剔除重复 {dropped}）→ "
          f"{len(hx)} 个 900-1200 字窗口；"
          f"刘慈欣参考 {len(lc_ref)} / 留出 {len(lc_held)}")

    vocab = mfw_profile(lc_ref, 60)
    mu, sd = delta_profile(lc_ref, vocab)

    def D(t):
        f = _freqs(t, vocab)
        return st.mean([abs(f[i] - mu[i]) / sd[i] for i in range(len(vocab))])

    D_lc = [D(t) for t in lc_held]
    D_hx = [D(t) for t in hx]
    pc = lambda v, q: sorted(v)[min(len(v) - 1, int(q * len(v)))]
    print("\n" + "-" * 88)
    print("1. 到刘慈欣参考池的 D 分布")
    print("-" * 88)
    for name, v in (("刘慈欣留出", D_lc), ("何夕（同体裁）", D_hx)):
        print(f"  {name:<12} n={len(v):>4}  中位 {st.median(v):.3f}  "
              f"P10 {pc(v,.1):.3f}  P90 {pc(v,.9):.3f}")
    print(f"  参照：七位网文中位 0.825；我的 288 份 AI 样本中位 1.130")
    print(f"\n  两两 AUC（何夕 vs 刘慈欣）：{auc(D_hx, D_lc):.3f}")
    print(f"  何夕窗口 D≤0.764（作者留出中位）的比例："
          f"{sum(1 for x in D_hx if x <= 0.764) / len(D_hx):.1%}")

    # ---------------------------------------------------------------- 分类
    print("\n" + "-" * 88)
    print("2. 九作者最近重心分类（各作者各自 z 化）")
    print("-" * 88)
    authors = {"刘慈欣": lc_ref, "何夕": hx}
    for p in sorted(glob.glob(str(ROOT / "data/corpora/webnovels/*.txt"))):
        t = read_any(Path(p))
        w = windows_of(t, cap=120)
        if len(w) >= 60:
            authors[Path(p).stem] = w
    ref_, test_ = {}, {}
    for nm, w in authors.items():
        w = w[:]
        random.shuffle(w)
        half = max(20, len(w) // 2)
        ref_[nm], test_[nm] = w[:half], w[half:half + 40]
    voc = mfw_profile([x for nm in authors for x in ref_[nm]], 60)
    prof = {nm: delta_profile(ref_[nm], voc) for nm in authors}
    hit = tot = 0
    rec = {nm: [0, 0] for nm in authors}
    for nm in authors:
        for t in test_[nm]:
            ds = {}
            for o in authors:
                f = _freqs(t, voc)
                ds[o] = st.mean([abs(f[i] - prof[o][0][i]) / prof[o][1][i]
                                 for i in range(len(voc))])
            pred = min(ds, key=ds.get)
            hit += pred == nm
            tot += 1
            rec[nm][1] += 1
            rec[nm][0] += pred == nm
    print(f"  总正确率 {hit}/{tot} = {hit / tot:.1%}（随机 {1 / len(authors):.1%}）")
    print("  召回：" + "  ".join(f"{nm} {a}/{b}" for nm, (a, b) in rec.items()))

    # ---------------------------------------------------------------- 方向
    print("\n" + "-" * 88)
    print("3. 偏离方向：三组样本相对刘慈欣的 60 维 z 向量")
    print("-" * 88)

    def mean_zvec(ts):
        vs = [zvec(t, vocab, mu, sd) for t in ts]
        return [st.mean(v[i] for v in vs) for i in range(len(vocab))]

    samples = []
    for d in sorted(glob.glob(str(RES / "samples_reg*"))):
        mp = Path(d) / "_meta.json"
        if not mp.exists():
            mp = RES / ("prompts_" + Path(d).name.replace("samples_", "")) / "_meta.json"
        if not mp.exists():
            continue
        for stem in json.loads(mp.read_text(encoding="utf-8")):
            p = Path(d) / f"{stem}.md"
            if p.exists():
                samples.append(p.read_text(encoding="utf-8", errors="replace"))
    web = []
    for p in sorted(glob.glob(str(ROOT / "data/corpora/webnovels/*.txt"))):
        web.extend(windows_of(read_any(Path(p)), cap=80))
    zv_hx, zv_ai, zv_web = mean_zvec(hx), mean_zvec(samples), mean_zvec(web)
    norm = lambda v: math.sqrt(sum(x * x for x in v))
    print(f"  |何夕| {norm(zv_hx):.2f}   |AI 样本| {norm(zv_ai):.2f}   |网文| {norm(zv_web):.2f}")
    print(f"  夹角余弦：何夕×AI {cos(zv_hx, zv_ai):.3f}   何夕×网文 {cos(zv_hx, zv_web):.3f}   "
          f"AI×网文 {cos(zv_ai, zv_web):.3f}")
    idx = sorted(range(len(vocab)), key=lambda i: -abs(zv_ai[i]))[:8]
    print("  最大偏离项（AI）：" + "  ".join(
        f"{vocab[i]}{zv_ai[i]:+.1f}σ(何夕{zv_hx[i]:+.1f})" for i in idx))

    # ---------------------------------------------------------------- 绝对量
    print("\n" + "-" * 88)
    print("4. 关键绝对量：何夕是不是也「不像」我建的那套基线")
    print("-" * 88)

    def agg(ts, k=60):
        ts = ts[:k]
        rows = []
        for t in ts:
            v = var_dims(t)
            r = rp(t)
            rows.append(dict(
                句长中位=st.median([n_chars(s) for s in t.split("。") if s.strip()] or [0]),
                句长CV=v["句长CV"], MATTR=v["MATTR"],
                的每千=t.count("的") * 1000.0 / max(1, n_chars(t)),
                宽顶针=wide_anad(t)[0], 顶针=r["anadiplo"], 不是X是Y=r["notx_isy"],
                对话占比=narr_dims(t)["dialogue_line_share"], 段数=v["段数"]))
        return {k: st.median([x[k] for x in rows]) for k in rows[0]}

    a_lc, a_hx, a_ai = agg(lc_held), agg(hx), agg(samples)
    web_agg = agg(web, 60)
    print(f"  {'量':<10}{'刘慈欣':>9}{'何夕':>9}{'AI样本':>9}{'网文':>9}")
    for k in a_lc:
        f = lambda x: f"{x:9.2f}"
        print(f"  {k:<10}{f(a_lc[k])}{f(a_hx[k])}{f(a_ai[k])}{f(web_agg[k])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
