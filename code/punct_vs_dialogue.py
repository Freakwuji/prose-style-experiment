# -*- coding: utf-8 -*-
"""C1 第三刀：标点密度是不是「对话多」的影子？

检验三个假设：
 H1 机器稿 dial_ratio 更高（对话占比）→ 若是，标点密度差主要来自对话
 H2 punct_dens 与 dial_ratio 强相关（跨 84 篇合并的 Pearson r）
 H3 只看**纯叙述部分**（剔除含引号的句子），标点密度差是否还在

若 H3 成立（剔除对话后差距缩小到不可分），则「标点密度」不是独立边界，
而是「对话/叙述配比」的代理 —— 这直接改变 C9 的表述。

用法：python -X utf8 code/punct_vs_dialogue.py [--json]
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from style_fingerprint import feats   # noqa: E402

R = ROOT / "results"
PC = set("，、；：。！？…—“”「」『』")
CJK = lambda s: sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")   # noqa: E731


def auc(pos, neg):
    c = 0.0
    for a in pos:
        for b in neg:
            c += 1.0 if a > b else (0.5 if a == b else 0.0)
    return c / (len(pos) * len(neg))


def narration_dens(t):
    sents = [s for s in re.split(r"(?<=[。！？…])", t) if s.strip()]
    narr = "".join(s for s in sents if "“" not in s and "「" not in s)
    n = CJK(narr)
    if n < 150:
        return None
    return sum(1 for ch in narr if ch in PC) / n


def boot(h, b, rng, n=2000):
    bs = []
    for _ in range(n):
        hh = [h[rng.randrange(len(h))] for _ in h]
        bb = [b[rng.randrange(len(b))] for _ in b]
        bs.append(auc(bb, hh))
    bs.sort()
    return bs[int(0.025 * n)], bs[int(0.975 * n) - 1]


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    import random
    rng = random.Random(20261204)
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    ht = [x["text"] for x in corp["human"]]
    mt = [x["text"] for x in corp["machine"]]
    H = [feats(t) for t in ht]
    M = [feats(t) for t in mt]
    out = {}

    hd = [x["dial_ratio"] for x in H]
    md = [x["dial_ratio"] for x in M]
    lo, hi = boot(hd, md, rng)
    print("== H1 对话占比 dial_ratio：人 %.3f vs 机 %.3f，AUC %.3f [%.3f, %.3f]"
          % (st.mean(hd), st.mean(md), auc(md, hd), lo, hi))
    out["dial_ratio"] = {"human": round(st.mean(hd), 3), "machine": round(st.mean(md), 3),
                         "auc": round(auc(md, hd), 3), "lo": round(lo, 3), "hi": round(hi, 3)}

    hx = [x["punct_dens"] for x in H]
    mx_ = [x["punct_dens"] for x in M]
    xs, ys = hd + md, hx + mx_
    mxx, myy = st.mean(xs), st.mean(ys)
    r = (sum((p - mxx) * (q - myy) for p, q in zip(xs, ys))
         / ((sum((p - mxx) ** 2 for p in xs) ** 0.5) * (sum((q - myy) ** 2 for q in ys) ** 0.5)))
    print("== H2 r(punct_dens, dial_ratio) = %.3f（n=%d 合并）" % (r, len(xs)))
    out["r_dial_punct"] = round(r, 3)

    hn = [x for x in map(narration_dens, ht) if x]
    mn = [x for x in map(narration_dens, mt) if x]
    lo, hi = boot(hn, mn, rng)
    print("== H3 纯叙述部分标点密度：人 %.4f（n=%d）vs 机 %.4f（n=%d），AUC %.3f [%.3f, %.3f]"
          % (st.mean(hn), len(hn), st.mean(mn), len(mn), auc(mn, hn), lo, hi))
    out["narration"] = {"human": round(st.mean(hn), 4), "machine": round(st.mean(mn), 4),
                        "n": [len(hn), len(mn)], "auc": round(auc(mn, hn), 3),
                        "lo": round(lo, 3), "hi": round(hi, 3)}

    full_auc = auc(mx_, hx)
    shrink = (full_auc - 0.5) - (auc(mn, hn) - 0.5)
    print("\n   AUC 全量 %.3f → 剔除对话后 %.3f（可分性下降 %.3f）"
          % (full_auc, auc(mn, hn), shrink))
    print("   判定：%s" % ("标点密度主要是**对话配比**的代理（H3 成立）"
                          if auc(mn, hn) < full_auc - 0.15
                          else "剔掉对话后差距仍在，标点密度是独立差异（H3 不成立）"))
    out["full_auc"] = round(full_auc, 3)
    if a.json:
        (R / "punct_vs_dialogue.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                                  encoding="utf-8", newline="")
        print("→ results/punct_vs_dialogue.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
