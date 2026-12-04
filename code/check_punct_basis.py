# -*- coding: utf-8 -*-
"""核实 gen_v5 的口径争议：标点密度含不含引号，结论会不一样吗？

对 42 篇人类 / 42 篇机器 / 4 篇 gen_v5 各算两版密度：
  incl = 全部标点（含引号）÷ 汉字     ← 与 feats.punct_dens 同口径
  excl = 去掉引号后的标点 ÷ 汉字
再算"引号对数/千字"，看是不是靠少用引号换来的达标。

用法：python -X utf8 code/check_punct_basis.py [--json]
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

R = ROOT / "results"
PUNCT = set("，。！？；：、“”‘’「」『』（）《》—…·,.!?;:\"'()<>-~～")
QUOTES = set("“”‘’「」『』\"'（）《》")
CJK = lambda s: sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")   # noqa: E731


def dens(t):
    n = max(1, CJK(t))
    inc = sum(1 for ch in t if ch in PUNCT)
    quo = sum(1 for ch in t if ch in QUOTES)
    return {"incl": inc / n, "excl": (inc - quo) / n,
            "quote_per_1k": 1000 * quo / n,
            "pairs_per_1k": 1000 * (t.count("“") + t.count("「")) / n}


def mean(rows):
    return {k: round(st.mean([r[k] for r in rows]), 4) for k in rows[0]}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    H = mean([dens(x["text"]) for x in corp["human"]])
    M = mean([dens(x["text"]) for x in corp["machine"]])
    gen = sorted((R / "gen_v5").glob("*.md"))
    G = mean([dens(p.read_text(encoding="utf-8")) for p in gen])

    print("== 标点密度口径核实（三组一起看）")
    print("   %-8s %8s %8s %8s %8s" % ("", "含引号", "去引号", "引号/千字", "引号对/千字"))
    for tag, d in (("人类", H), ("机器", M), ("gen_v5", G)):
        print("   %-8s %8.4f %8.4f %8.1f %8.1f"
              % (tag, d["incl"], d["excl"], d["quote_per_1k"], d["pairs_per_1k"]))
    print("\n   含引号口径：gen %+0.1f%% vs 人类｜去引号口径：gen %+0.1f%% vs 人类"
          % (100 * (G["incl"] / H["incl"] - 1), 100 * (G["excl"] / H["excl"] - 1)))
    print("   引号用量：gen 是人类引号对数的 %.0f%%" % (100 * G["pairs_per_1k"] / H["pairs_per_1k"]))
    verdict = ("达标的很大一部分来自「少用引号」：去引号口径下 gen 反而偏高 %.0f%%"
               % (100 * (G["excl"] / H["excl"] - 1)) if G["excl"] > H["excl"]
               else "去引号口径下仍不高于人类，达标不是靠少用引号")
    print("   判定：%s" % verdict)
    if a.json:
        (R / "check_punct_basis.json").write_text(
            json.dumps({"human": H, "machine": M, "gen_v5": G,
                        "gen_files": [p.name for p in gen]}, ensure_ascii=False, indent=1),
            encoding="utf-8", newline="")
        print("→ results/check_punct_basis.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
