# -*- coding: utf-8 -*-
"""局部改写（段级，~450 汉字/块）：量化「被迫衔接」时代价是什么。

假设：模型做不到「人那种衔接」，只会做「机械复现」（顶针）→ O3 降但 C3 升。
"""
import json
import statistics as st
import sys
from pathlib import Path
sys.path.insert(0, "code")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import cohesion as K
import cue_detect as C
from gen_r102 import call

TMPL = """改写下面这一段，只做一件事：让相邻的句子接得上（复现上一句的实词、或指代、或用承接词起头）。
不许改情节、人物、对话内容，不许加新细节，字数差不多就行。直接输出改写后的段落。

=== 原文 ===
%s
=== 原文结束 ==="""

FILES = ["results/pool_200/s1n13_02.md", "results/pool_200/s1n13_03.md",
         "results/pool_200/s2n13_01.md", "results/pool_200/s2n13_02.md"]


def chunk(path: Path, want=440) -> str:
    paras = [p for p in path.read_text(encoding="utf-8-sig").split("\n") if p.strip()]
    buf, out = "", []
    for i, p in enumerate(paras):
        buf += p + "\n"
        if len(buf) >= want:
            out = [buf.strip()]
            return out[0]
    return buf.strip()


def score(t):
    r = K.rates(t)
    cu = C.score(t) or {}
    for code in ("C2", "C3", "C6"):
        r[code] = float((cu.get(code) or {}).get("rate", 0) or 0)
    return r


rows = []
for k, f in enumerate(FILES):
    t0 = chunk(Path(f))
    t1, secs = call(TMPL % t0, 991000 + k)
    a, b = score(t0), score(t1)
    rows.append({"file": f, "before": a, "after": b})
    print("%-28s %4d→%4d 字  O3 %6.1f→%6.1f  C3 %5.1f→%5.1f  S1 %5.1f→%5.1f  %.1fs"
          % (Path(f).name, a["n_hz"], b["n_hz"], a["O3"], b["O3"], a["C3"], b["C3"],
             a["S1"], b["S1"], secs), flush=True)

print("\n配对汇总（n=%d，块级改写）：" % len(rows))
summ = {}
for k in ("S1", "O3", "C2", "C3", "C6", "O1"):
    bef = [r["before"][k] for r in rows]
    aft = [r["after"][k] for r in rows]
    down = sum(1 for x, y in zip(bef, aft) if y < x)
    up = sum(1 for x, y in zip(bef, aft) if y > x)
    print("  %-4s 中位 %7.1f → %7.1f（Δ %+7.1f）｜降 %d／升 %d"
          % (k, st.median(bef), st.median(aft), st.median(aft) - st.median(bef), down, up))
    summ[k] = {"before": round(st.median(bef), 1), "after": round(st.median(aft), 1),
               "down": down, "up": up, "n": len(rows)}

Path("results/n18_chunk.json").write_text(
    json.dumps({"n": len(rows), "median": summ}, ensure_ascii=False, indent=1), encoding="utf-8")
print("→ results/n18_chunk.json")
