# -*- coding: utf-8 -*-
"""R359 测量：强调标点配额是否达成、结构门是否守住、句长形状是否保住。

用法：python -X utf8 code/ep_check.py
口径写死在 plans/207u：emphatic = (！+？+…+—) / 汉字 × 1000；E1 ∈[4,8]；E3 QVD ≤2.60。
"""
from __future__ import annotations

import json
import re
import shutil
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import path_check as P                      # noqa: E402
import apply_plan as A                      # noqa: E402
import qvd as Q                             # noqa: E402

PS = (0.10, 0.25, 0.50, 0.75, 0.90)
MARKS = ("！", "？", "…", "—")


CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")


def emp(texts: list[str]) -> float:
    cjk = sum(len(CJK.findall(t)) for t in texts)
    return sum(sum(t.count(m) for m in MARKS) for t in texts) / max(1, cjk) * 1000


def lens(text: str) -> list[int]:
    return [A.n(s) for p in text.split("\n") if p.strip() for s in A.split_keep(p)]


def main() -> int:
    src = ROOT / "results" / "gen_v9" / (
        sys.argv[sys.argv.index("--base") + 1] if "--base" in sys.argv else "q")
    dst = ROOT / "results" / "gen_v9" / (
        sys.argv[sys.argv.index("--dir") + 1] if "--dir" in sys.argv else "ep")
    if not (dst / "entities.json").exists():
        shutil.copy2(src / "entities.json", dst / "entities.json")
    ent = json.loads((dst / "entities.json").read_text(encoding="utf-8"))
    P.g.ENT = ent

    corp = json.loads((ROOT / "results" / "corpus_v2.json").read_text(encoding="utf-8"))
    H = [x for it in corp["human"] for x in lens(it["text"])]

    files = sorted(dst.glob("sc*.md"))
    print("件数 %d" % len(files))
    print("%-6s %7s %7s %7s %7s %6s %6s %6s" %
          ("件", "强调/千", "！", "？", "…", "—", "句变", "段变"))
    okg, rows = [], []
    for f in files:
        qf = src / f.name
        if not qf.exists():
            print("%-6s 缺底本" % f.stem)
            continue
        tq = qf.read_text(encoding="utf-8")
        te = f.read_text(encoding="utf-8")
        cjk = len(CJK.findall(te))
        per = [te.count(m) / max(1, cjk) * 1000 for m in MARKS]
        n0, n1 = len(lens(tq)), len(lens(te))
        p0 = len([x for x in tq.split("\n") if x.strip()])
        p1 = len([x for x in te.split("\n") if x.strip()])
        r = P.check_one(f.name, te, "A")
        if not r["fails"]:
            okg.append(f.stem)
        rows.append((f.stem, te, per, n0, n1, p0, p1, r))
        print("%-6s %7.2f %7d %7d %7d %7d %5.0f%% %5.0f%%" %
              (f.stem, sum(per), int(per[0]), int(per[1]), int(per[2]), int(per[3]),
               (n1 - n0) / max(1, n0) * 100, (p1 - p0) / max(1, p0) * 100))

    print("\n过门 %d/%d  %s" % (len(okg), len(rows), okg))
    for name, te, per, n0, n1, p0, p1, r in rows:
        if r["fails"]:
            print("  %s ✗ %s" % (name, "；".join(r["fails"][:3])))

    allq = [lens(x[1]) for x in rows]
    allL = [x for L in allq for x in L]
    v = Q.qvd(allL, H)
    print("\nE3 句长 QVD = %.2f 字（人类 %.0f 句）" % (v, len(H)))
    e = emp([x[1] for x in rows])
    print("E1 强调标点合计 %.2f/千字（目标 [4,8]，人类 8.07）" % e)

    if "--json" in sys.argv:
        p = ROOT / "results" / ("ep_check_" + dst.name + ".json")
        p.write_text(json.dumps({
            "emphatic_per_1000": e, "qvd": v, "gate_pass": len(okg), "gate_n": len(rows),
            "per_piece": [{"f": n, "emph": sum(per), "sents_q": n0, "sents_e": n1,
                           "paras_q": p0, "paras_e": p1, "fails": r["fails"]}
                          for n, te, per, n0, n1, p0, p1, r in rows],
        }, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
