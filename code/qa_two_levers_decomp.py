# -*- coding: utf-8 -*-
"""`plans/447` 附加分析（零调用）：四臂的失败原因分解——剩下的缺口到底在哪一门。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS      # noqa: E402

EDGE_LO, EDGE_HI = 39.13, 78.26
ARMS = [("原题 1200", "a_p12_v1", 1), ("原题 1800", "a_lenB_1800", 1),
        ("新题 1200", "a_q2_s1_c", 1), ("新题 2400", "a_q2_s1_c_2400", 1)]


def classify(ft):
    ln, o3, c3 = ft["len"], ft["O3c"], ft["C3"]
    if ln < 600:
        return "偏短"
    if ln > 900:
        return "偏长"
    if c3 != 0:
        return "C3"
    if o3 < EDGE_LO:
        return "O3c低"
    if o3 > EDGE_HI:
        return "O3c高"
    return "通过"


def main() -> int:
    out = {}
    print("%-10s %5s %7s %7s %7s %7s %7s %7s %7s" %
          ("臂", "n", "偏短", "C3", "偏长", "O3c低", "O3c高", "通过", "C3&短"))
    for name, tag, sc in ARMS:
        d = ROOT / "results" / "pool_n19" / tag
        rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % sc))]
        n = len(rows)
        cnt = {}
        for r in rows:
            cnt[classify(r)] = cnt.get(classify(r), 0) + 1
        both = sum(1 for r in rows if r["len"] < 600 and r["C3"] != 0)
        out[name] = {"n": n, "counts": cnt, "short_and_c3": both}
        print("%-10s %5d %6.1f%% %6.1f%% %6.1f%% %6.1f%% %6.1f%% %6.1f%% %6.1f%%" %
              (name, n, 100 * cnt.get("偏短", 0) / n, 100 * cnt.get("C3", 0) / n,
               100 * cnt.get("偏长", 0) / n, 100 * cnt.get("O3c低", 0) / n,
               100 * cnt.get("O3c高", 0) / n, 100 * cnt.get("通过", 0) / n,
               100 * both / n))
    (ROOT / "results" / "qa_two_levers_decomp.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n注：按「第一个不通过的门」归类（顺序 偏短→C3→偏长→O3c低→O3c高）；")
    print("    最右列「C3&短」= 同时偏短且 C3≠0 的比例，用来看联合失败。")
    print("→ results/qa_two_levers_decomp.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
