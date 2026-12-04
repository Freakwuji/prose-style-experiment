# -*- coding: utf-8 -*-
"""把任意目录的正文放到"形状"坐标系里，并对 R346 五条判据逐条给结论。

用途：`results/mech_disp`（机械标点重排的 `q`）不在 gen_v9 下，
`code/sd_check.py` 只认 gen_v9/sd，所以这里做一个通用版。

用法：
  python -X utf8 code/shape_verdict.py results/mech_disp [--vs results/gen_v9/q]
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import _gen_v6_c2_check as g                      # noqa: E402
import metric_screen as M                         # noqa: E402
from clause_density import per_text                # noqa: E402
from metrics_v2 import hz, sents                  # noqa: E402

HUMAN = {"sent_sd": 16.671, "long40_share": .175, "short15_share": .317,
         "sent_mean": 25.630, "sent_p90": 46.112,
         "clause_per_1000": 101.339, "punct_dens": .128}
MACH = {"sent_sd": 9.893, "long40_share": .038, "short15_share": .457,
        "sent_mean": 17.946, "sent_p90": 30.736,
        "clause_per_1000": 137.473, "punct_dens": .183}


def m1(t: str) -> dict:
    L = [hz(s) for s in sents(t)]
    r = g.fn_report("x", t)
    return {
        "n": len(L), "cjk": r["cjk"], "paras": r["paras"],
        "sent_mean": st.mean(L), "sent_sd": st.pstdev(L),
        "sent_p90": M._pctl(L, .90),
        "long40_share": sum(1 for x in L if x >= 40) / len(L),
        "short15_share": sum(1 for x in L if x <= 15) / len(L),
        "clause_per_1000": per_text(t)["clause_per_1000"],
        "punct_dens": r["punct_dens"],
    }


def main() -> int:
    d = ROOT / sys.argv[1]
    vs = None
    if "--vs" in sys.argv:
        vs = ROOT / sys.argv[sys.argv.index("--vs") + 1]
    rows = [m1(p.read_text(encoding="utf-8")) for p in sorted(d.glob("*.md"))]
    if not rows:
        print("没有文件")
        return 1
    keys = ["sent_mean", "sent_sd", "sent_p90", "long40_share", "short15_share",
            "clause_per_1000", "punct_dens"]
    print("%-16s %10s %10s %10s %9s" % ("指标", d.name, vs.name if vs else "", "人类", "位置"))
    vrows = [m1(p.read_text(encoding="utf-8")) for p in sorted(vs.glob("*.md"))] if vs else []
    for k in keys:
        v = st.mean([r[k] for r in rows])
        pos = (v - HUMAN[k]) / (MACH[k] - HUMAN[k])
        print("%-16s %10.3f %10s %10.3f %9.3f"
              % (k, v, ("%.3f" % st.mean([r[k] for r in vrows])) if vrows else "—",
                 HUMAN[k], pos))
    print("\n句数 %.0f ｜ 汉字 %.0f ｜ 段 %.0f"
          % (st.mean([r["n"] for r in rows]), st.mean([r["cjk"] for r in rows]),
             st.mean([r["paras"] for r in rows])))

    def A(k):
        return st.mean([r[k] for r in rows])

    print("\n===== R346 五条判据（对 mechanical 版）=====")
    print("C1 sent_sd %.2f ≥ 14.0：%s" % (A("sent_sd"), "✅" if A("sent_sd") >= 14 else "❌"))
    print("C2 ≥40占比 %.3f ≥ .15：%s" % (A("long40_share"), "✅" if A("long40_share") >= .15 else "❌"))
    print("C3 ≤15占比 %.3f ≥ .27：%s" % (A("short15_share"), "✅" if A("short15_share") >= .27 else "❌"))
    print("C4 均长 %.2f ∈[23,28]：%s" % (A("sent_mean"), "✅" if 23 <= A("sent_mean") <= 28 else "❌"))
    print("C5 分句 %.1f≤125 且 标点 %.4f≤.150：%s"
          % (A("clause_per_1000"), A("punct_dens"),
             "✅" if A("clause_per_1000") <= 125 and A("punct_dens") <= .150 else "❌"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
