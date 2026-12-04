# -*- coding: utf-8 -*-
"""离散度差距的分解：**有多少是标点可回收的**。

做法：对同一批文本做两件事，比较句长形状
  ①原样；②用 `code/mech_disp.process` 只改标点（句号↔逗号）做爬山重排。
分别对 **人类语料 / 机器语料** 做，回答两个问题：
  - 机器文本的 `sent_sd` 能不能靠标点推到人类水平？→ 能，则"离散度"不深；
  - 人类文本重排后会不会被推离人类？→ 会，则爬山目标本身有偏。

用法：
  python -X utf8 code/mech_decomp.py [--json]
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import mech_disp as MD                            # noqa: E402
import metric_screen as M                         # noqa: E402
from metrics_v2 import hz, sents                  # noqa: E402

R = ROOT / "results"


def shape(t: str) -> dict:
    L = [hz(s) for s in sents(t)]
    m = st.mean(L)
    return {"mean": m, "sd": st.pstdev(L), "p90": M._pctl(L, .90),
            "long": sum(1 for x in L if x >= 40) / len(L),
            "short": sum(1 for x in L if x <= 15) / len(L), "n": len(L)}


def run(label: str, texts: list[str]) -> dict:
    before = [shape(t) for t in texts]
    after = [shape(MD.process(t)) for t in texts]
    print("\n[%s] n=%d" % (label, len(texts)))
    print("  %-12s %8s %8s %8s %8s %8s" % ("", "均长", "SD", "p90", "≥40占比", "≤15占比"))
    for tag, rows in (("原样", before), ("标点重排", after)):
        print("  %-12s %8.2f %8.2f %8.2f %8.3f %8.3f"
              % (tag, st.mean([r["mean"] for r in rows]), st.mean([r["sd"] for r in rows]),
                 st.mean([r["p90"] for r in rows]), st.mean([r["long"] for r in rows]),
                 st.mean([r["short"] for r in rows])))
    return {"label": label, "n": len(texts),
            "before": {k: st.mean([r[k] for r in before]) for k in before[0]},
            "after": {k: st.mean([r[k] for r in after]) for k in after[0]}}


def main() -> int:
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    out = [run("人类语料", [d["text"] for d in corp["human"]]),
           run("机器语料", [d["text"] for d in corp["machine"]])]

    h, mc = out[0], out[1]
    print("\n===== 分解 =====")
    print("人类 SD %.2f ｜ 机器 SD %.2f ｜ 差距 %.2f"
          % (h["before"]["sd"], mc["before"]["sd"], h["before"]["sd"] - mc["before"]["sd"]))
    print("机器只改标点后 SD %.2f（回收了差距的 %.0f%%）"
          % (mc["after"]["sd"],
             100 * (mc["after"]["sd"] - mc["before"]["sd"]) /
             (h["before"]["sd"] - mc["before"]["sd"]) if h["before"]["sd"] > mc["before"]["sd"] else 0))
    print("人类被重排后 SD %.2f（变化 %+.2f，检验爬山目标是否把人也推偏）"
          % (h["after"]["sd"], h["after"]["sd"] - h["before"]["sd"]))

    if "--json" in sys.argv:
        p = R / "mech_decomp.json"
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
