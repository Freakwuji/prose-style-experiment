# -*- coding: utf-8 -*-
"""R289 改写幅度审计：模型到底改了什么？

比较去标点后的原文与改写（difflib 相似度），并统计「纯标点搬运」的篇数与句号/逗号变化。

用法：python -X utf8 code/rewrite_audit.py --json
"""
from __future__ import annotations

import difflib
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def cjk(t: str) -> str:
    return "".join(ch for ch in t if "\u4e00" <= ch <= "\u9fff")


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    src = {x["rid"]: x["text"] for x in
           json.loads((ROOT / "results" / "rewrite_inputs.json").read_text(encoding="utf-8"))["items"]}
    out = {}
    for i in (1, 2, 3):
        p = ROOT / "results" / ("rewrite_out_%d.json" % i)
        if p.exists():
            for it in json.loads(p.read_text(encoding="utf-8"))["items"]:
                out[it["rid"]] = it["text"]
    rows = []
    print("== R289 改写幅度（%d 篇）" % len(out))
    for rid in sorted(out):
        s, d = src[rid], out[rid]
        cs, cd = cjk(s), cjk(d)
        sim = difflib.SequenceMatcher(None, cs, cd).ratio()
        rows.append({"rid": rid, "sim": round(sim, 4), "ident": cs == cd,
                     "period_src": s.count("。"), "period_dst": d.count("。"),
                     "comma_src": s.count("，"), "comma_dst": d.count("，"),
                     "para_src": len([x for x in s.split("\n") if x.strip()]),
                     "para_dst": len([x for x in d.split("\n") if x.strip()])})
        print("   %s 相似度 %.4f｜去标点后%s｜句号 %d→%d｜逗号 %d→%d｜段 %d→%d"
              % (rid, sim, "完全相同" if cs == cd else "有改动",
                 s.count("。"), d.count("。"), s.count("，"), d.count("，"),
                 rows[-1]["para_src"], rows[-1]["para_dst"]))
    ident = sum(1 for r in rows if r["ident"])
    print("\n   纯标点搬运（去标点后完全一致）：%d/%d 篇" % (ident, len(rows)))
    print("   平均相似度 %.4f｜句号总数 %d→%d｜段总数 %d→%d"
          % (st.mean([r["sim"] for r in rows]), sum(r["period_src"] for r in rows),
             sum(r["period_dst"] for r in rows), sum(r["para_src"] for r in rows),
             sum(r["para_dst"] for r in rows)))
    res = {"rows": rows, "identical_after_strip": ident,
           "sim_mean": round(st.mean([r["sim"] for r in rows]), 4),
           "period": [sum(r["period_src"] for r in rows), sum(r["period_dst"] for r in rows)],
           "para": [sum(r["para_src"] for r in rows), sum(r["para_dst"] for r in rows)]}
    if a.json:
        (ROOT / "results" / "rewrite_audit.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ results/rewrite_audit.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
