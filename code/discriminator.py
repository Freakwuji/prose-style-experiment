# -*- coding: utf-8 -*-
"""判别器验证：虚词 Delta 能不能把「刘慈欣的 1200 字片段」和「AI 的 1200 字样本」分开。

为什么要按 1200 字切：AI 样本都是 ≈1200 字，而参照池的篇有 3 千到 37 万字。
虚词密度的估计噪声随长度下降，直接拿长文与短文比，会把「长度差」误读成「风格差」。
所以这里把参照池与留出池都切成 1200 字片段，与 AI 样本同长度档比较。

只用参照池 20 篇建中心；留出池 6 篇全程不参与任何参数估计。
输出 results/discriminator.json。
"""
import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

import corpus_pools as cp                          # noqa: E402
from split_liucixin import SRC, split_works         # noqa: E402
from narrative_dims import FUNCWORDS, funcword_vector, narr_dims  # noqa: E402

RES = ROOT / "results"
OUT = RES / "discriminator.json"
CHUNK = 1200


def chunks(text: str, size: int = CHUNK):
    t = re.sub(r"\s", "", text)
    return [t[i:i + size] for i in range(0, len(t) - size + 1, size)]


def load_works(nums):
    text = SRC.read_text(encoding="utf-8-sig", errors="replace")
    _, works, _ = split_works(text)
    by = {w["num"]: w for w in works}
    return {n: cp.clean(by[n]["body"], n)[0] for n in nums}


def delta(v, c, s):
    return sum(abs(v[w] - c[w]) / s[w] for w in FUNCWORDS) / len(FUNCWORDS)


def main() -> int:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    ref = load_works(pools["reference"]["nums"])
    held = load_works(pools["heldout"]["nums"])

    # 中心只用参照池
    vecs = [funcword_vector(t) for t in ref.values()]
    c = {w: sum(v[w] for v in vecs) / len(vecs) for w in FUNCWORDS}
    s = {w: (st.pstdev([v[w] for v in vecs]) or 1e-6) for w in FUNCWORDS}

    ref_ch = [delta(funcword_vector(x), c, s) for t in ref.values() for x in chunks(t)]
    held_ch = [delta(funcword_vector(x), c, s) for t in held.values() for x in chunks(t)]
    ai = []
    for d in sorted(RES.glob("samples*")):
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.md")):
            if f.name.startswith("_"):
                continue
            t = f.read_text(encoding="utf-8", errors="replace")
            if len(t) >= 200:
                ai.append(delta(funcword_vector(t), c, s))

    def desc(xs):
        return (f"n={len(xs):>4} mean={sum(xs)/len(xs):.3f} sd={st.pstdev(xs):.3f} "
                f"min={min(xs):.3f} max={max(xs):.3f} "
                f"p95={st.quantiles(xs, n=20)[18]:.3f}")

    print("--- 虚词 Delta（1200 字同长度档）---")
    print(f"参照池片段（同作者·样本内）  {desc(ref_ch)}")
    print(f"留出池片段（同作者·样本外）  {desc(held_ch)}")
    print(f"AI 样本                      {desc(ai)}")

    def auc(pos, neg):
        tot = len(pos) * len(neg)
        hit = sum(1 for p in pos for n in neg if p < n)
        return hit / tot

    print("\n--- 判别力 ---")
    a1, a2 = auc(held_ch, ai), auc(ref_ch, ai)
    print(f"AUC 留出池 vs AI = {a1:.4f}   （0.5=瞎猜，1.0=完全分开）")
    print(f"AUC 参照池 vs AI = {a2:.4f}   （样本内，作上界参考）")

    # 阈值：参照池片段的 95 分位
    thr = st.quantiles(ref_ch, n=20)[18]
    tpr = sum(1 for x in held_ch if x < thr) / len(held_ch)
    tnr = sum(1 for x in ai if x >= thr) / len(ai)
    print(f"\n阈值 = 参照池 p95 = {thr:.3f}")
    print(f"  留出池判为「同一作者」 {tpr:.2%}（{len(held_ch)} 段）")
    print(f"  AI 判为「非同一作者」  {tnr:.2%}（{len(ai)} 份）")
    print(f"  平衡准确率 = {(tpr + tnr) / 2:.3f}")

    # 对照：单根「的」密度
    ref_de = [narr_dims(x)["de_per1k"] for t in ref.values() for x in chunks(t)]
    held_de = [narr_dims(x)["de_per1k"] for t in held.values() for x in chunks(t)]
    ai_de = [narr_dims(f.read_text(encoding="utf-8", errors="replace"))["de_per1k"]
             for d in sorted(RES.glob("samples*")) if d.is_dir()
             for f in sorted(d.glob("*.md")) if not f.name.startswith("_")]
    print(f"\n对照·单根「的」密度 AUC（留出 vs AI）= "
          f"{sum(1 for p in held_de for n in ai_de if p > n) / (len(held_de) * len(ai_de)):.4f}")
    print(f"  刘 {sum(ref_de)/len(ref_de):.2f} vs AI {sum(ai_de)/len(ai_de):.2f}")

    OUT.write_text(json.dumps({
        "chunk": CHUNK,
        "ref": {"n": len(ref_ch), "mean": round(sum(ref_ch) / len(ref_ch), 4),
                "sd": round(st.pstdev(ref_ch), 4), "p95": round(thr, 4)},
        "heldout": {"n": len(held_ch), "mean": round(sum(held_ch) / len(held_ch), 4),
                    "sd": round(st.pstdev(held_ch), 4)},
        "ai": {"n": len(ai), "mean": round(sum(ai) / len(ai), 4), "sd": round(st.pstdev(ai), 4)},
        "auc_heldout_vs_ai": round(a1, 4), "auc_ref_vs_ai": round(a2, 4),
        "threshold_p95": round(thr, 4), "tpr": round(tpr, 4), "tnr": round(tnr, 4),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
