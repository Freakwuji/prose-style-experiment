# -*- coding: utf-8 -*-
"""B3 话题回归分层：把"回访"拆成主线物件与呼应物件，分别看间隔。

旧口径（metrics_v2.b4）把所有出现 ≥3 次的内容 2-gram 混在一起算平均间隔，
会把"本来就该首尾各出现一次"的呼应型物件也算成"不回访"。本脚本分三层：

  主线（≥5 句里出现 ≥3 次）：应高频回访，间隔应小
  次线（出现 2–3 次）：允许隔得远
  呼应（恰好 2 次）：首尾型，间隔可以很大，不该计入"不回访"

每层报：篇均间隔、最大间隔的中位数、以及人机 AUC。

用法：python -X utf8 code/topic_layer.py [--json]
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
CJK = re.compile(r"[\u4e00-\u9fff]")
SENT = re.compile(r"[^。！？…\n]+[。！？…]*")
STOP = set("的了在是我你他她它们这那有和就不都也很还只把被让给从对向与又再才没一个什么自己时候现在因为所以但是然后如果这样那样")


def sents(t):
    return [s for s in SENT.findall(t) if len(CJK.findall(s)) >= 2]


def layer(t):
    ss = sents(t)
    idx = {}
    for si, s in enumerate(ss):
        for i in range(len(s) - 1):
            g = s[i:i + 2]
            if len(CJK.findall(g)) < 2 or g in STOP:
                continue
            if i and s[i - 1:i + 1] in STOP:
                continue
            idx.setdefault(g, set()).add(si)
    layers = {"main": [], "sub": [], "echo": []}
    for g, poss in idx.items():
        k = len(poss)
        if k < 2:
            continue
        gaps = [b - a for a, b in zip(sorted(poss), sorted(poss)[1:])]
        if k >= 3:
            layers["main"] += gaps
        elif k == 2:
            layers["echo"] += gaps
        else:
            layers["sub"] += gaps
    out = {}
    for k, v in layers.items():
        out[k] = st.mean(v) if v else 0.0
    # 最大间隔（同层内取各 token 的最大间隔再平均）
    mx = {"main": [], "sub": [], "echo": []}
    for g, poss in idx.items():
        p = sorted(poss)
        if len(p) < 2:
            continue
        key = "main" if len(p) >= 3 else "echo"
        mx[key].append(max(b - a for a, b in zip(p, p[1:])))
    for k in ("main", "echo"):
        out[k + "_maxgap"] = st.mean(mx[k]) if mx[k] else 0.0
    return out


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
    H = [layer(x["text"]) for x in corp["human"]]
    M = [layer(x["text"]) for x in corp["machine"]]
    gen = [layer(p.read_text(encoding="utf-8")) for p in sorted((R / "gen_v5").glob("*.md"))]
    keys = ["main", "main_maxgap", "echo", "echo_maxgap"]
    print("== B3 话题回归分层（间隔以「句」计）")
    print("   %-12s %9s %9s %9s %8s" % ("层", "人类", "机器", "gen_v5", "AUC(机/人)"))
    out = {}
    for k in keys:
        h = st.mean([x[k] for x in H])
        m = st.mean([x[k] for x in M])
        g = st.mean([x[k] for x in gen]) if gen else 0
        v = auc([x[k] for x in M], [x[k] for x in H])
        print("   %-12s %9.2f %9.2f %9.2f %8.3f" % (k, h, m, g, v))
        out[k] = {"human": round(h, 2), "machine": round(m, 2),
                  "gen_v5": round(g, 2), "auc": round(v, 3)}
    print("\n   解读：main 是主线物件（≥3 次），echo 是呼应物件（恰好 2 次，允许隔得远）。")
    print("   旧 b4 把两者混算，等于用「呼应物件本来该远」去惩罚机器。")
    if a.json:
        (R / "topic_layer.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                            encoding="utf-8", newline="")
        print("→ results/topic_layer.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
