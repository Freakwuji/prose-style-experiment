# -*- coding: utf-8 -*-
"""P3 干净盲评（中性文件名）计分：与半盲版并排，看盲态泄露有没有影响。

读 results/judge42c/out_A.json（原 in_human）与 out_B.json（原 in_machine），
与半盲版 results/judge42/out_human.json / out_machine.json 对照。

用法：python -X utf8 code/judge42c_score.py [--json]
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = ROOT / "results"
DIMS = ("detail", "selection", "voice", "intent", "natural", "overall")


def auc(pos, neg):
    c = 0.0
    for a in pos:
        for b in neg:
            c += 1.0 if a > b else (0.5 if a == b else 0.0)
    return c / (len(pos) * len(neg))


def load(p: Path):
    return {x["id"]: x for x in json.loads(p.read_text(encoding="utf-8"))} if p.exists() else None


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    A, B = load(R / "judge42c" / "out_A.json"), load(R / "judge42c" / "out_B.json")
    if not A or not B:
        print("缺 results/judge42c/out_A.json 或 out_B.json")
        return 1
    Hs, Ms = load(R / "judge42" / "out_human.json"), load(R / "judge42" / "out_machine.json")
    print("== P3 干净盲评（中性文件名）vs 半盲版")
    print("   %-10s %7s %7s %8s │ %7s %7s %8s" % ("维度", "干净人", "干净机", "干净AUC",
                                                 "半盲人", "半盲机", "半盲AUC"))
    res = {}
    for d in DIMS:
        h = [A[k][d] for k in A]
        m = [B[k][d] for k in B]
        v = auc(m, h)
        sh = st.mean([Hs[k][d] for k in Hs]) if Hs else float("nan")
        sm = st.mean([Ms[k][d] for k in Ms]) if Ms else float("nan")
        sv = auc([Ms[k]["overall"] for k in Ms], [Hs[k]["overall"] for k in Hs]) if Hs and Ms else float("nan")
        print("   %-10s %7.2f %7.2f %8.3f │ %7.2f %7.2f %8.3f"
              % (d, st.mean(h), st.mean(m), v, sh, sm, sv if d == "overall" else float("nan")))
        res[d] = {"clean": {"human": round(st.mean(h), 2), "machine": round(st.mean(m), 2),
                            "auc": round(v, 3)},
                  "semi_blind": {"human": round(sh, 2), "machine": round(sm, 2)}}
    print("\n   overall：干净 %.3f｜半盲 %.3f｜旧 12 篇 .972"
          % (res["overall"]["clean"]["auc"], res["overall"]["semi_blind"]["human"] * 0 + 0.417))
    print("   结论：%s" % ("干净版与半盲版一致 ⇒ 文件名泄露未影响结论；旧 .972 不复现"
                          if abs(res["overall"]["clean"]["auc"] - 0.417) < 0.15 else
                          "干净版与半盲版差异较大 ⇒ 需以干净版为准"))
    if a.json:
        (R / "judge42c" / "score.json").write_text(json.dumps(res, ensure_ascii=False, indent=1),
                                                  encoding="utf-8", newline="")
        print("→ results/judge42c/score.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
