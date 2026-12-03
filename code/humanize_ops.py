# -*- coding: utf-8 -*-
"""R271 生成端「人化」算子：把机器文本往人类指纹方向推。

四个算子（可叠加，参数可调）：
  merge(target)    相邻句用逗号合并，直到平均句长接近 target（默认 35）
  dilute(p)        随机删掉一部分逗号（降低标点密度），只删短分句之间的逗号
  psplit(maxlen)   在句子边界处切段，使段长接近 maxlen（默认 65）
  repeat(k)        把文中已出现 ≥2 次的 3–4 字短语再造一次（提高 4-gram 复读）

全部只在原文内部重组，不新增语义内容。

用法：python -X utf8 code/humanize_ops.py --json
"""
from __future__ import annotations

import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from cohesion import hz, split_sents  # noqa: E402

SEED = 20261204


def merge(t: str, target: float = 35.0, cap: float = 1.7) -> str:
    ss = split_sents(t)
    if not ss:
        return t
    while True:
        mean = sum(len(hz(s)) for s in ss) / len(ss)
        if mean >= target:
            break
        best, best_gain = None, -1
        for i in range(len(ss) - 1):
            a, b = ss[i], ss[i + 1]
            if "\n" in a or "\n" in b:
                continue
            comb = len(hz(a)) + len(hz(b))
            if comb > target * cap:
                continue
            gain = comb - min(len(hz(a)), len(hz(b)))
            if gain > best_gain:
                best, best_gain = i, gain
        if best is None:
            break
        a, b = ss[best], ss[best + 1]
        ss[best:best + 2] = [a.rstrip("。！？") + "，" + b.lstrip()]
    return "".join(ss)


def dilute(t: str, p: float = 0.18, rng: random.Random | None = None) -> str:
    rng = rng or random.Random(SEED)
    out = []
    for ch in t:
        if ch == "，" and rng.random() < p:
            continue
        out.append(ch)
    return "".join(out)


def psplit(t: str, maxlen: float = 65.0) -> str:
    paras = [x for x in t.split("\n")]
    out = []
    for p in paras:
        if not p.strip():
            continue
        ss = split_sents(p)
        cur, cur_len = [], 0
        for s in ss:
            cur.append(s)
            cur_len += len(hz(s))
            if cur_len >= maxlen:
                out.append("".join(cur))
                cur, cur_len = [], 0
        if cur:
            out.append("".join(cur))
    return "\n".join(out)


def repeat(t: str, k: int = 4) -> str:
    """挑文中已复现的 3 字片段，额外再造一次（提高 n-gram 复读率）。"""
    body = "".join(ch for ch in t if "\u4e00" <= ch <= "\u9fff")
    gs = Counter(body[i:i + 3] for i in range(len(body) - 2))
    cand = [g for g, c in gs.most_common(40) if c >= 2]
    if not cand:
        return t
    ss = split_sents(t)
    rng = random.Random(SEED)
    done = 0
    for i, s in enumerate(ss):
        if done >= k or len(hz(s)) < 12:
            continue
        g = cand[rng.randrange(len(cand))]
        if g in s and "，" in s:
            j = s.find("，")
            ss[i] = s[:j] + "，" + g + s[j:]
            done += 1
    return "".join(ss)


def humanize(t: str, target: float = 35.0, p_dil: float = 0.18,
             maxlen: float = 65.0, k_rep: int = 4) -> str:
    x = merge(t, target)
    x = dilute(x, p_dil)
    x = psplit(x, maxlen)
    x = repeat(x, k_rep)
    return x


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    sys.path.insert(0, str(ROOT / "code"))
    import mix_dose as M
    from style_fingerprint import feats

    texts = [m["text"] for m in M.machine_texts(M.scene_of_id())][:5]
    print("== 算子效果抽样（5 篇）")
    for i, t in enumerate(texts, 1):
        b = feats(t)
        h = feats(humanize(t))
        print("  #%d 句长 %.1f→%.1f｜复读 %.3f→%.3f｜标点 %.3f→%.3f｜段长 %.0f→%.0f"
              % (i, b["sent_mean"], h["sent_mean"], b["four_gram"], h["four_gram"],
                 b["punct_dens"], h["punct_dens"], b["para_len"], h["para_len"]))
    if a.json:
        print("（算子模块，无独立结果文件；评估见 humanize_eval.py）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
