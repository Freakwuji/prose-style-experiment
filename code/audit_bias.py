# -*- coding: utf-8 -*-
"""偏差审计：五把尺子回头量自己。

只读，零生成。五个问题：

A. 仪器可靠吗？—— 分半信度（奇偶句拼接）+ Spearman-Brown 校正。
   若 Delta 在 1000 字样本上信度很低，则所有臂间差都在量噪声。
B. 度量被谁主导？—— 逐变量 |z| 分摊；稀字 vs 高频字。
C. 语域偏置有多大？—— 样本与作者参考窗口的对话行占比差；
   用「无对话作者窗口」重建参照池，看批次排名是否翻。
D. 负对照：别的中文作者离刘慈欣多远？—— 网文语料 700-1300 字窗口。
E. 效应 vs 噪声：同臂内标准差与臂间差之比。

用法：python code/audit_bias.py
"""
from __future__ import annotations

import glob
import json
import re
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from batch import delta, delta_profile, mfw_profile, _freqs            # noqa: E402
from metrics import n_chars, sentences                                # noqa: E402
from narrative_dims import narr_dims                                  # noqa: E402
from variance_metrics import var_dims                                 # noqa: E402
from run_batch import author_windows, profile                         # noqa: E402
from corpus_pools import clean                                        # noqa: E402
from split_liucixin import SRC, split_works                           # noqa: E402
import corpus_pools as cp                                             # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


# ------------------------------------------------------------------ 工具
def pearson(x, y):
    n = len(x)
    if n < 3:
        return float("nan")
    mx, my = st.mean(x), st.mean(y)
    num = sum((a - mx) * (b - my) for a, b in zip(x, y))
    dx = sum((a - mx) ** 2 for a in x) ** 0.5
    dy = sum((b - my) ** 2 for b in y) ** 0.5
    return num / (dx * dy) if dx * dy else float("nan")


def spearman(x, y):
    def rank(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r
    return pearson(rank(x), rank(y))


def odd_even(t: str):
    ss = [s for s in sentences(t) if s.strip()]
    if len(ss) < 6:
        return None, None
    a = "".join(ss[0::2])
    b = "".join(ss[1::2])
    if n_chars(a) < 300 or n_chars(b) < 300:
        return None, None
    return a, b


def sb(r):
    return 2 * r / (1 + r) if r > -1 else float("nan")


# ------------------------------------------------------------------ 载入
def load_samples():
    rows = []
    for d in sorted(glob.glob(str(RES / "samples_reg*")),
                    key=lambda p: int(re.search(r"reg(\d+)", p).group(1))):
        batch = re.search(r"(reg\d+)", d).group(1)
        mp = RES / f"prompts_{batch}" / "_meta.json"
        if not mp.exists():
            continue
        meta = json.loads(mp.read_text(encoding="utf-8"))
        for stem, info in meta.items():
            p = Path(d) / f"{stem}.md"
            if not p.exists():
                continue
            t = p.read_text(encoding="utf-8", errors="replace")
            arm = (info.get("arm") or info.get("tag") or info.get("register")
                   or info.get("tier") or "?")
            rows.append(dict(batch=batch, stem=stem, arm=arm, text=t,
                             chars=n_chars(t),
                             dlg=narr_dims(t)["dialogue_line_share"]))
    return rows


def load_author():
    allp = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    ref = author_windows(allp["pools"]["reference"]["nums"], by)
    held = author_windows(allp.get("hold_out_nums", []), by)
    return ref, held


def load_webnovels(n_per_file=45, lo=700, hi=1300):
    out = []
    for p in sorted(glob.glob(str(ROOT / "data/corpora/webnovels/*.txt"))):
        t = Path(p).read_text(encoding="utf-8", errors="replace")
        paras = [x.strip() for x in t.splitlines() if x.strip()]
        buf, wins = "", []
        step = max(1, len(paras) // (n_per_file * 3))
        for x in paras[::step]:
            buf = (buf + "\n" + x) if buf else x
            if n_chars(buf) >= lo:
                if n_chars(buf) <= hi:
                    wins.append(buf)
                buf = ""
                if len(wins) >= n_per_file:
                    break
        out.extend(wins)
    return out


def main():
    print("=" * 88)
    print("偏差审计（只读，零生成）")
    print("=" * 88)

    rows = load_samples()
    ref, held = load_author()
    vocab, mu, sd = profile()
    print(f"样本 {len(rows)} 份 / {len({r['batch'] for r in rows})} 批；"
          f"作者参考窗口 {len(ref)} 个；留出窗口 {len(held)} 个；变量 {len(vocab)} 个")

    for r in rows:
        r["da"] = delta(r["text"], vocab, mu, sd)
        v = var_dims(r["text"])
        r["cv"] = v["句长CV"]
        r["mattr"] = v["MATTR"]

    # ---------------------------------------------------------------- A
    print("\n" + "-" * 88)
    print("A. 分半信度（奇句 vs 偶句，Spearman-Brown 校正到全长）")
    print("-" * 88)
    for name, fn in (("D作者(60变量)", lambda t: delta(t, vocab, mu, sd)),
                     ("句长CV", lambda t: var_dims(t)["句长CV"]),
                     ("MTLD", lambda t: var_dims(t)["MTLD"])):
        xs, ys = [], []
        for r in rows:
            a, b = odd_even(r["text"])
            if not a:
                continue
            xs.append(fn(a))
            ys.append(fn(b))
        rr = pearson(xs, ys)
        print(f"  {name:<14} n={len(xs):>3}  r半={rr:.3f}  SB全长信度={sb(rr):.3f}")

    # ---------------------------------------------------------------- B
    print("\n" + "-" * 88)
    print("B. Delta 被哪些变量主导（全部样本的平均 |z| 分摊）")
    print("-" * 88)
    contrib = [0.0] * len(vocab)
    for r in rows:
        f = _freqs(r["text"], vocab)
        for i in range(len(vocab)):
            contrib[i] += abs(f[i] - mu[i]) / sd[i] / len(rows)
    tot = sum(contrib) / len(vocab)
    order = sorted(range(len(vocab)), key=lambda i: -contrib[i])
    print(f"  平均 |z| = {tot:.3f}；前 10 个变量贡献 "
          f"{sum(contrib[i] for i in order[:10]) / sum(contrib):.1%} 的总偏离")
    print("  " + "  ".join(f"{vocab[i]}({mu[i]:.1f}/千,{contrib[i]:.2f})" for i in order[:10]))
    lo_q = [i for i in range(len(vocab)) if mu[i] < 1.0]
    hi_q = [i for i in range(len(vocab)) if mu[i] >= 5.0]
    sh = lambda idx: sum(contrib[i] for i in idx) / sum(contrib) if idx else 0
    print(f"  稀少变量（<1/千，n={len(lo_q)}）占总偏离 {sh(lo_q):.1%}；"
          f"高频变量（≥5/千，n={len(hi_q)}）占 {sh(hi_q):.1%}")

    # 只用高频 30 个变量重建 Delta（同时重算 mu/sd）
    ref_u = [t for t in ref]
    v2 = [vocab[i] for i in sorted(range(len(vocab)), key=lambda i: -mu[i])[:30]]
    mu2, sd2 = delta_profile(ref_u, v2)
    xs = [delta(r["text"], vocab, mu, sd) for r in rows]
    ys = [delta(r["text"], v2, mu2, sd2) for r in rows]
    print(f"  60 变量 vs 高频 30 变量：逐样本 Spearman = {spearman(xs, ys):.3f}")
    print(f"  作者留出窗口中位：60变量 {st.median([delta(t, vocab, mu, sd) for t in held]):.3f}"
          f"  / 30变量 {st.median([delta(t, v2, mu2, sd2) for t in held]):.3f}")

    # ---------------------------------------------------------------- C
    print("\n" + "-" * 88)
    print("C. 语域偏置：对话行占比")
    print("-" * 88)
    d_ref = sorted(narr_dims(t)["dialogue_line_share"] for t in ref)
    d_s = sorted(r["dlg"] for r in rows)
    pc = lambda v, q: v[min(len(v) - 1, int(q * len(v)))]
    print(f"  作者参考窗口  中位 {st.median(d_ref):.2f}%  "
          f"P10 {pc(d_ref,.1):.2f}  P90 {pc(d_ref,.9):.2f}")
    print(f"  我的 288 样本 中位 {st.median(d_s):.2f}%  "
          f"P10 {pc(d_s,.1):.2f}  P90 {pc(d_s,.9):.2f}")
    quiet = [t for t in ref if narr_dims(t)["dialogue_line_share"] < 5]
    print(f"  无对话作者窗口（<5%）：{len(quiet)} 个")
    if len(quiet) >= 60:
        vq = mfw_profile(quiet, 60)
        muq, sdq = delta_profile(quiet, vq)
        for r in rows:
            r["da_q"] = delta(r["text"], vq, muq, sdq)
            r["dq"] = delta(r["text"], vocab, mu, sd)
        rr = pearson([r["dq"] for r in rows], [r["da_q"] for r in rows])
        print(f"  同一批样本：D(混合池) vs D(无对话池) 逐样本 r = {rr:.3f}")
        byb = {}
        for r in rows:
            byb.setdefault(r["batch"], []).append(r)
        bh1 = {b: st.median([x["dq"] for x in v]) for b, v in byb.items()}
        bh2 = {b: st.median([x["da_q"] for x in v]) for b, v in byb.items()}
        bs = sorted(bh1)
        print(f"  批次排名 Spearman = {spearman([bh1[b] for b in bs], [bh2[b] for b in bs]):.3f}")
        print(f"  混合池中位 {st.median(list(bh1.values())):.3f} → "
              f"无对话池中位 {st.median(list(bh2.values())):.3f}")
        print(f"  作者留出窗口对无对话池：中位 "
              f"{st.median([delta(t, vq, muq, sdq) for t in held]):.3f}")

    # ---------------------------------------------------------------- D
    print("\n" + "-" * 88)
    print("D. 负对照：别的中文作者（网文）与刘慈欣的距离")
    print("-" * 88)
    web = load_webnovels()
    if web:
        dw = [delta(t, vocab, mu, sd) for t in web]
        dh = [delta(t, vocab, mu, sd) for t in held]
        ds = [r["da"] for r in rows]
        print(f"  网文人类窗口 n={len(dw)}  中位 {st.median(dw):.3f}  "
              f"P10 {pc(sorted(dw),.1):.3f}  P90 {pc(sorted(dw),.9):.3f}")
        print(f"  刘慈欣留出窗口 n={len(dh)} 中位 {st.median(dh):.3f}")
        print(f"  我的 AI 样本 n={len(ds)}     中位 {st.median(ds):.3f}")
        print(f"  网文窗口对话行占比中位 {st.median([narr_dims(t)['dialogue_line_share'] for t in web]):.2f}%")

    # ---------------------------------------------------------------- E
    print("\n" + "-" * 88)
    print("E. 效应 vs 噪声（同批内：臂间差 / 同臂内 sd）")
    print("-" * 88)
    byb = {}
    for r in rows:
        byb.setdefault(r["batch"], {}).setdefault(r["arm"], []).append(r["da"])
    ratios, lines = [], []
    for b in sorted(byb, key=lambda x: int(re.sub(r"\D", "", x))):
        arms = byb[b]
        if len(arms) < 2:
            continue
        sds = [st.pstdev(v) for v in arms.values() if len(v) >= 3]
        if not sds:
            continue
        pooled = (sum(s * s for s in sds) / len(sds)) ** 0.5
        meds = sorted(st.median(v) for v in arms.values())
        gap = max(meds) - min(meds)
        ratio = gap / pooled if pooled else float("inf")
        ratios.append(ratio)
        lines.append(f"  {b:<7} 臂数 {len(arms)}  臂间差 {gap:.3f}  同臂sd {pooled:.3f}  "
                     f"比值 {ratio:.2f}")
    print("\n".join(lines))
    if ratios:
        print(f"\n  {len(ratios)} 批的两臂设计：比值中位 {st.median(ratios):.2f}；"
              f"比值 <1（效应小于自身噪声）的批 {sum(1 for x in ratios if x < 1)}/{len(ratios)}；"
              f"<2 的 {sum(1 for x in ratios if x < 2)}/{len(ratios)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
