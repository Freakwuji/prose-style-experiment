# -*- coding: utf-8 -*-
"""C1 收尾：把「分句密度」量化。合并只把 。 换成 ，（标点总数不变），
所以标点密度的真实来源是**每句里有多少个逗号级分句**。

给人类 vs 机器的：分句/句、分句平均长度、以及"分句间靠什么连"（逗号 vs 虚词）。

用法：python -X utf8 code/clause_density.py [--json]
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
SENT = re.compile(r"[^。！？…\n]+[。！？…]*")
CLAUSE = re.compile(r"[^，、；：。！？…\n]+")
LINK = ("的", "了", "着", "得", "地", "把", "被", "将", "对", "向", "在")


def per_text(t):
    sents = [s for s in SENT.findall(t) if CJK(s) > 1]
    if not sents:
        return None
    cs, lens = [], []
    for s in sents:
        cl = [c for c in CLAUSE.findall(s) if CJK(c) >= 1]
        cs.append(len(cl))
        lens += [CJK(c) for c in cl]
    total_cjk = CJK(t)
    link_cnt = sum(t.count(x) for x in LINK)
    return {"clause_per_sent": st.mean(cs), "clause_len": st.mean(lens),
            "sent_len": st.mean([CJK(s) for s in sents]),
            "clause_per_1000": 1000 * sum(cs) / max(1, total_cjk),
            "link_per_1000": 1000 * link_cnt / max(1, total_cjk),
            "link_per_clause": link_cnt / max(1, sum(cs))}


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
    H = [x for x in map(per_text, [i["text"] for i in corp["human"]]) if x]
    M = [x for x in map(per_text, [i["text"] for i in corp["machine"]]) if x]
    print("== C1 分句密度：标点密度到底由什么决定（42/42）")
    print("   %-18s %9s %9s %8s" % ("指标", "人类", "机器", "AUC"))
    out = {}
    for k in ("clause_per_sent", "clause_len", "sent_len", "clause_per_1000",
              "link_per_1000", "link_per_clause"):
        h = st.mean([x[k] for x in H])
        m = st.mean([x[k] for x in M])
        print("   %-18s %9.2f %9.2f %8.3f" % (k, h, m, auc([x[k] for x in M], [x[k] for x in H])))
        out[k] = {"human": round(h, 3), "machine": round(m, 3),
                  "auc": round(auc([x[k] for x in M], [x[k] for x in H]), 3)}
    print("\n   解读：分句/句 与 分句长度 决定逗号数量；link_per_clause 决定这些分句是"
          "「用逗号断开」还是「用虚词连成一句」。")
    # 反事实：若机器的分句数降到人类水平（每千字 101 个分句），句末点不变（58.5/千字），
    # 则句中点/千字 ≈ 101 - 58.5 ≈ 42，人类实际 63.5（说明还能更低，因为人类句末点更少）
    h, m = out["clause_per_sent"], out["clause_len"]
    term_rate = 58.5        # 机器句末点/千字（punct_decomp.json）
    new_intra = out["clause_per_1000"]["human"] - term_rate
    print("   反事实：分句数降到人类水平（%.1f/千字）→ 句中点/千字 ≈ %.1f（人类实际 %.1f）"
          % (out["clause_per_1000"]["human"], new_intra, 63.5))
    out["counterfactual_intra_rate"] = round(new_intra, 2)
    if a.json:
        (R / "clause_density.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                               encoding="utf-8", newline="")
        print("→ results/clause_density.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
