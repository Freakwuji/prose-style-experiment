# -*- coding: utf-8 -*-
"""P2 口径审计：同一批稿子，换口径结论会不会变？

对 人类42 / 机器42 / gen_v5 各算四套口径的标点密度与句长，报区间：
  密度A 含引号（=一只旧口径 feats.punct_dens）
  密度B 去引号
  句长1 只按 。！？… 切（引号内句末点也算）
  句长2 先按 。！？… 切再按 ！？ 细分（更碎）
另外报"若有 ±7% 口径差，AUC 会怎么动"：用密度A/B 各算一次 AUC。

判定：若某个指标在不同口径下"可分/不可分"结论翻转，则它不能单独引用。

用法：python -X utf8 code/basis_audit.py [--json]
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

R = ROOT / "results"
CJK = lambda s: sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")   # noqa: E731
PUNCT = set("，。！？；：、“”‘’「」『』（）《》—…·")
QUOTES = set("“”‘’「」『』")
END = set("。！？…")


def dens(t, quotes: bool):
    n = max(1, CJK(t))
    p = sum(1 for ch in t if ch in PUNCT and (quotes or ch not in QUOTES))
    return p / n


def sents_loose(t):
    return [s for s in re.split(r"(?<=[。！？…])", t) if CJK(s) > 1]


def sents_tight(t):
    ss = []
    for s in sents_loose(t):
        ss += [x for x in re.split(r"(?<=[！？])", s) if CJK(x) > 1]
    return ss


def sent_mean(t, tight: bool):
    ss = sents_tight(t) if tight else sents_loose(t)
    return st.mean([CJK(s) for s in ss]) if ss else 0.0


def auc(pos, neg):
    c = 0.0
    for a in pos:
        for b in neg:
            c += 1.0 if a > b else (0.5 if a == b else 0.0)
    return c / (len(pos) * len(neg))


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    ht = [x["text"] for x in corp["human"]]
    mt = [x["text"] for x in corp["machine"]]
    gen = [p.read_text(encoding="utf-8") for p in sorted((R / "gen_v5").glob("*.md"))]

    def block(tag, texts):
        d = {
            "densA": st.mean([dens(t, True) for t in texts]),
            "densB": st.mean([dens(t, False) for t in texts]),
            "sent_loose": st.mean([sent_mean(t, False) for t in texts]),
            "sent_tight": st.mean([sent_mean(t, True) for t in texts]),
        }
        print("   %-8s 密度A %.4f｜密度B %.4f｜句长(松) %5.2f｜句长(紧) %5.2f"
              % (tag, d["densA"], d["densB"], d["sent_loose"], d["sent_tight"]))
        return d

    print("== P2 口径审计：四个口径并列（人 42 / 机 42 / gen_v5 4）")
    H, M, G = block("人类", ht), block("机器", mt), block("gen_v5", gen)

    print("\n   同一指标换口径后的 AUC：")
    res = {}
    for name, fn in (("密度A(含引号)", lambda t: dens(t, True)),
                     ("密度B(去引号)", lambda t: dens(t, False)),
                     ("句长(松)", lambda t: sent_mean(t, False)),
                     ("句长(紧)", lambda t: sent_mean(t, True))):
        p = auc([fn(t) for t in mt], [fn(t) for t in ht])
        res[name] = round(p, 3)
        print("     %-14s AUC %.3f" % (name, p))

    print("\n   结论稳定性：%s" % (
        "稳定（密度两口径都强可分、句长两口径都强可分）"
        if all(abs(v - 0.5) > 0.3 for v in res.values()) else "**存在口径依赖**"))
    out = {"human": H, "machine": M, "gen_v5": G, "auc_by_basis": res}
    if a.json:
        (R / "basis_audit.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                            encoding="utf-8", newline="")
        print("→ results/basis_audit.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
