# -*- coding: utf-8 -*-
"""C1 第二刀：把「标点密度」拆成两部分，看差距到底在哪。

punct_dens = 句中停顿（，、；：）+ 句末（。！？…）  + 引号/破折号
拆开后按 每千汉字 计：
  term_rate  句末点数/千字  → 反映**断句密度**（合并句子可改）
  intra_rate 句中点数/千字  → 反映**分句密度**（合并句子改不了）
  quote_rate 引号破折号/千字

再算「如果只把句末压到人类水平，punct_dens 会是多少」——这就是 C1 能拿到的最好成绩上限。

用法：python -X utf8 code/punct_decomp.py [--json]
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

R = ROOT / "results"
TERM = set("。！？…")
INTRA = set("，、；：—～·")
QUOTE = set("“”「」『』\"'（）《》")

CJK = lambda s: sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")   # noqa: E731


def parts(t):
    n = max(1, CJK(t))
    term = sum(1 for ch in t if ch in TERM)
    intra = sum(1 for ch in t if ch in INTRA)
    quote = sum(1 for ch in t if ch in QUOTE)
    return {"cjk": n, "term": term, "intra": intra, "quote": quote,
            "term_rate": 1000 * term / n, "intra_rate": 1000 * intra / n,
            "quote_rate": 1000 * quote / n,
            "punct_dens": (term + intra + quote) / n}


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
    H = [parts(x["text"]) for x in corp["human"]]
    M = [parts(x["text"]) for x in corp["machine"]]

    print("== C1 标点密度分解（每千汉字，42/42）")
    print("   %-12s %9s %9s %9s" % ("分量", "人类", "机器", "机器/人类"))
    keys = ("term_rate", "intra_rate", "quote_rate", "punct_dens")
    out = {"n": [len(H), len(M)]}
    for k in keys:
        h = st.mean([x[k] for x in H])
        m = st.mean([x[k] for x in M])
        print("   %-12s %9.1f %9.1f %9.2f" % (k, h, m, m / h if h else 0))
        out[k] = {"human": round(h, 2), "machine": round(m, 2),
                  "ratio": round(m / h, 3) if h else None,
                  "auc": round(auc([x[k] for x in M], [x[k] for x in H]), 3)}
    print("   （punct_dens 单位是「个/汉字」，其余是「个/千汉字」）")

    # 上下界：只压句末 / 只压句中 / 两者都压
    h = {k: st.mean([x[k] for x in H]) for k in keys}
    m = {k: st.mean([x[k] for x in M]) for k in keys}
    n_m = st.mean([x["cjk"] for x in M])
    sim = lambda term, intra: (term / 1000 + intra / 1000 + m["quote_rate"] / 1000)  # noqa: E731
    print("\n   只把句末压到人类水平 → punct_dens = %.4f（人类 %.4f）"
          % (sim(h["term_rate"], m["intra_rate"]), h["punct_dens"]))
    print("   只把句中压到人类水平 → punct_dens = %.4f" % sim(m["term_rate"], h["intra_rate"]))
    print("   两者都压到人类水平 → punct_dens = %.4f" % sim(h["term_rate"], h["intra_rate"]))
    print("\n   即：合并句子最多能吃掉差距的 %.0f%%，剩下的必须靠减少句中分句。"
          % (100 * (m["punct_dens"] - sim(h["term_rate"], m["intra_rate"]))
             / (m["punct_dens"] - h["punct_dens"])))
    out["bounds"] = {"term_only": round(sim(h["term_rate"], m["intra_rate"]), 4),
                     "intra_only": round(sim(m["term_rate"], h["intra_rate"]), 4),
                     "both": round(sim(h["term_rate"], h["intra_rate"]), 4),
                     "share_term_only": round((m["punct_dens"] - sim(h["term_rate"], m["intra_rate"]))
                                              / (m["punct_dens"] - h["punct_dens"]), 3)}
    # 每句逗号数
    def cps(texts):
        v = []
        for t in texts:
            sents = [s for s in t.replace("\n", "。").split("。") if CJK(s) > 1]
            intra = sum(1 for ch in t if ch in INTRA)
            v.append(intra / max(1, len(sents)))
        return st.mean(v)
    hc, mc = cps([x["text"] for x in corp["human"]]), cps([x["text"] for x in corp["machine"]])
    print("   每句句中点数：人类 %.2f｜机器 %.2f" % (hc, mc))
    out["intra_per_sent"] = {"human": round(hc, 2), "machine": round(mc, 2)}
    if a.json:
        (R / "punct_decomp.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                             encoding="utf-8", newline="")
        print("\n→ results/punct_decomp.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
