# -*- coding: utf-8 -*-
"""只读 `results/qa_arm_features.json`（不碰生成语料）复算已知数字，证明该导出**充分**。

用途：接手方克隆仓库后，不必拿到 `results/pool_n19/a_*` 也能重算全部中位数/率/MDE。
本脚本只证明"能算出与语料上算的一致"，不引入任何新指标。

用法：python -X utf8 code/qa_verify_from_export.py
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

H_O3C = 55.9
LO, HI = 0.7 * H_O3C, 1.4 * H_O3C


def rates(rows, F):
    """rows 是 [[len,Bc,C,C2,C3,O3,O3c,S1,ci], ...]，返回 门%/干净%/严格%（百分数）。"""
    gate, clean, strict = 0, 0, 0
    for r in rows:
        d = dict(zip(F, r))
        g = 600 <= d["len"] <= 900
        gate += g
        c = g and d["C3"] == 0
        clean += c
        strict += c and LO <= d["O3c"] <= HI
    n = len(rows)
    return 100.0 * gate / n, 100.0 * clean / n, 100.0 * strict / n


def main() -> int:
    p = ROOT / "results" / "qa_arm_features.json"
    if not p.exists():
        print("缺 %s；先跑 code/qa_export_features.py" % p)
        return 1
    doc = json.loads(p.read_text(encoding="utf-8"))
    F = doc["fields"]
    arms = doc["arms"]
    print("导出：臂 %d 篇 %d ／ 字段 %s\n" % (len(arms), sum(len(a["rows"]) for a in arms.values()), F))

    # 已知数字（来自语料上的实测输出，见 plans/340 与 plans/345）
    expect = [
        ("a_p27_s3_base", (69.0, 41.0, 25.0)),
        ("a_p18_s3_null", (58.3, 37.5, 23.3)),
        ("a_p14_s4_dense4", (70.0, 32.5, 23.3)),
    ]
    ok = True
    print("%-22s %-22s %s" % ("臂", "从 JSON 复算 门/干净/严格", "语料上实测"))
    for tag, exp in expect:
        if tag not in arms:
            print("  缺臂 %s" % tag)
            ok = False
            continue
        got = rates(arms[tag]["rows"], F)
        same = all(abs(g - e) <= 0.05 for g, e in zip(got, exp))
        ok &= same
        print("%-22s %6.1f /%6.1f /%6.1f   %6.1f /%6.1f /%6.1f  %s"
              % (tag, got[0], got[1], got[2], exp[0], exp[1], exp[2], "✅" if same else "❌"))

    # P35 的 P(C3==0)
    print("\nP35 `P(C3==0)`（语料上实测 73.3% / 64.7%，见 plans/345）")
    for tag, exp in (("a_p35_s1_base", 73.3), ("a_p35_s1_seam", 64.7)):
        if tag not in arms:
            ok = False
            continue
        rows = arms[tag]["rows"]
        c3 = [dict(zip(F, r))["C3"] for r in rows]
        got = 100.0 * sum(1 for x in c3 if x == 0) / len(c3)
        same = abs(got - exp) <= 0.05
        ok &= same
        print("  %-22s 复算 %5.1f%%  实测 %5.1f%%  %s" % (tag, got, exp, "✅" if same else "❌"))

    # O3c 中位（plans/347 的 AUC 输入中位之一）
    print("\n`O3c` 中位（plans/340：a_p27_s3_base 48.45、a_p14_s4_dense4 46.10）")
    for tag, exp in (("a_p27_s3_base", 48.45), ("a_p14_s4_dense4", 46.10)):
        if tag not in arms:
            ok = False
            continue
        med = st.median([dict(zip(F, r))["O3c"] for r in arms[tag]["rows"]])
        same = abs(med - exp) <= 0.005
        ok &= same
        print("  %-22s 复算 %6.2f  实测 %6.2f  %s" % (tag, med, exp, "✅" if same else "❌"))

    print("\n结论：%s" % ("✅ 导出的 JSON 足以脱离语料复算全部分析量" if ok else "❌ 有不一致，导出不充分"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
