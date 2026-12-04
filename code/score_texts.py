# -*- coding: utf-8 -*-
"""通用打分器：给任意一批中文正文打分，并与人类/机器基线并排。

指标（本轮新口径）：标点密度、句长均值、P90、长句占比、话题回归间隔、
虚词/分句、分句数/千字、段落长度、对话占比、引号对数、一逗到底占比。

用法：
  python -X utf8 code/score_texts.py results/gen_v5
  python -X utf8 code/score_texts.py results/gen_v5 --json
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

from style_fingerprint import feats     # noqa: E402
from metrics_v2 import b4                # noqa: E402
from clause_density import per_text      # noqa: E402
from pipeline_v5 import split_q, risk    # noqa: E402

R = ROOT / "results"
CJK = lambda s: sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")   # noqa: E731


def score(t: str) -> dict:
    f = feats(t)
    ss = [CJK(s) for s in split_q(t)]
    ss.sort()
    p90 = ss[min(len(ss) - 1, int(0.9 * (len(ss) - 1)))] if ss else 0
    cd = per_text(t) or {}
    r = risk(t)
    q = t.count("“")
    return {"punct": f["punct_dens"], "sent": f["sent_mean"], "p90": p90,
            "long_share": sum(1 for x in ss if x >= 70) / max(1, len(ss)),
            "b4": b4(t)["mean_gap"], "link_per_clause": cd.get("link_per_clause", 0),
            "clause_per_1000": cd.get("clause_per_1000", 0),
            "para": f["para_len"], "dial": f["dial_ratio"], "quotes": q,
            "comma_gt6": r["comma_gt6"], "four_gram": f["four_gram"]}


def base(corp_key: str) -> dict:
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    rows = [score(x["text"]) for x in corp[corp_key]]
    return {k: st.mean([r[k] for r in rows]) for k in rows[0]}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    d = Path(a.dir)
    files = sorted([p for p in d.glob("*.md") if p.is_file()])
    if not files:
        print("没找到 .md：%s" % d)
        return 1
    rows = {}
    for p in files:
        t = p.read_text(encoding="utf-8")
        rows[p.name] = score(t)
        print("%-20s 汉字 %4d" % (p.name, CJK(t)))
    H, M = base("human"), base("machine")
    keys = list(rows[files[0].name].keys())
    head = {"human": H, "machine": M, "this": {k: st.mean([r[k] for r in rows.values()]) for k in keys}}
    print("\n   %-16s %8s %8s %8s" % ("指标", "人类", "机器", "本批"))
    for k in keys:
        print("   %-16s %8.3f %8.3f %8.3f" % (k, H[k], M[k], head["this"][k]))
    print("\n   与人类基线的距离（相对差，0=完全一致）：")
    for k in keys:
        if abs(H[k]) > 1e-9:
            rel = (head["this"][k] - H[k]) / abs(H[k])
            print("   %-16s %+6.1f%%" % (k, 100 * rel))
    if a.json:
        (d / "score.json").write_text(json.dumps({"per_file": rows, "baseline": head},
                                                 ensure_ascii=False, indent=1),
                                      encoding="utf-8", newline="")
        print("\n→ %s" % (d / "score.json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
