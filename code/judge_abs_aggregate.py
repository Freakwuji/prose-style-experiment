# -*- coding: utf-8 -*-
"""R262/R263 汇总：绝对评分（原名 vs 匿名）的人机分差与 AUC。

读 results/judge_abs_{inputs,anon}.json 的 queue 与 picks：
  results/judge_abs_picks_a.json、judge_abs_picks_b.json   （原名版）
  results/judge_abs_anon_picks_a.json、judge_abs_anon_picks_b.json （匿名版）

用法：python -X utf8 code/judge_abs_aggregate.py --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
DIMS = ("detail", "selection", "voice", "intent", "natural", "overall")


def auc(pos, neg):
    if not pos or not neg:
        return None
    c = 0.0
    for a in pos:
        for b in neg:
            c += 1.0 if a > b else (0.5 if a == b else 0.0)
    return round(c / (len(pos) * len(neg)), 3)


def load(picks_files, items_file):
    q = {x["aid"]: x["queue"] for x in
         json.loads((RES / items_file).read_text(encoding="utf-8"))["items"]}
    got = {}
    for f in picks_files:
        p = RES / f
        if p.exists():
            for r in json.loads(p.read_text(encoding="utf-8"))["items"]:
                got[r["aid"]] = r
    return q, got


def report(tag, q, got):
    hum = [got[a] for a in got if q.get(a) == "human"]
    mac = [got[a] for a in got if q.get(a) == "machine"]
    print("== %s（人写 %d 段、机器 %d 段）" % (tag, len(hum), len(mac)))
    out = {}
    for d in DIMS:
        if not hum or not mac:
            continue
        hv = [float(x[d]) for x in hum if d in x]
        mv = [float(x[d]) for x in mac if d in x]
        a = auc(mv, hv)   # AUC = P(机器 > 人写)；<.5 表示人写更高
        print("   %-9s 人写 %.2f｜机器 %.2f｜差 %+.2f｜AUC(机>人) %.3f"
              % (d, st.mean(hv), st.mean(mv), st.mean(mv) - st.mean(hv), a or 0))
        out[d] = {"human": round(st.mean(hv), 2), "machine": round(st.mean(mv), 2),
                  "diff": round(st.mean(mv) - st.mean(hv), 2), "auc": a}
    return out


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    out = {}
    q, got = load(["judge_abs_picks_a.json", "judge_abs_picks_b.json"], "judge_abs_inputs.json")
    if got:
        out["named"] = report("R262 原名版", q, got)
    q2, got2 = load(["judge_abs_anon_picks_a.json", "judge_abs_anon_picks_b.json"],
                    "judge_abs_anon.json")
    if got2:
        out["anon"] = report("R263 匿名版", q2, got2)
    if a.json:
        (RES / "judge_abs.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                            encoding="utf-8", newline="")
        print("\n→ results/judge_abs.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
