# -*- coding: utf-8 -*-
"""R268 人格化判官：三种人设是否给出同样选择、以及是否仍然 100% 认出原稿。

用法：python -X utf8 code/judge_persona_aggregate.py --json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PERSONAS = {"pe1": "责任编辑", "pe2": "普通读者", "pe3": "文体学者"}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    pairs = {p["pid"]: p for p in
             json.loads((RES / "judge_form_inputs.json").read_text(encoding="utf-8"))["pairs"]}
    got = {}
    for name in PERSONAS:
        f = RES / ("judge_persona_%s.json" % name)
        if f.exists():
            got[name] = {r["pid"]: r["choice"] for r in
                         json.loads(f.read_text(encoding="utf-8"))["picks"]}
    pids = sorted(set.intersection(*(set(v) for v in got.values()))) if got else []
    print("== R268 三种人设（n=%d 对，均为「人写原文 vs 同段改形式」）" % len(pids))
    out = {}
    for name, label in PERSONAS.items():
        if name not in got:
            continue
        v = got[name]
        hit = sum(1 for p in pids if v[p] == pairs[p]["draft_side"])
        print("   %-8s 改动段被判人写 %d/%d" % (label, hit, len(pids)))
        out[name] = {"label": label, "hits": hit, "n": len(pids)}
    if len(got) >= 2:
        names = list(got)
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                agree = sum(1 for p in pids if got[names[i]][p] == got[names[j]][p])
                print("   %s ↔ %s 一致 %d/%d" % (PERSONAS[names[i]], PERSONAS[names[j]],
                                               agree, len(pids)))
                out.setdefault("agree", {})["%s_%s" % (names[i], names[j])] = agree
        allsame = sum(1 for p in pids if len({got[n][p] for n in names}) == 1)
        print("   三方全同：%d/%d" % (allsame, len(pids)))
        out["all_same"] = allsame
    if a.json:
        (RES / "judge_persona.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                               encoding="utf-8", newline="")
        print("→ results/judge_persona.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
