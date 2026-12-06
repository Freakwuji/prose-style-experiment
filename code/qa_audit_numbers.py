# -*- coding: utf-8 -*-
"""`plans/396`：数字自查器——把已写进报告的头条数重算一遍（只读、零调用）。

用法：python -X utf8 code/qa_audit_numbers.py    # 全部一致退出 0，有漂移退出 2
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS                               # noqa: E402
import build_pool_specs as BPS                          # noqa: E402
import cohesion as K                                    # noqa: E402
import h_band_lead as HB                                # noqa: E402
import qa_p3_cvgate as G                                # noqa: E402
from qa_p3_other_genre import windows                   # noqa: E402

SEPS = "，、；：,;:"
FLOOR = 0.496
CACHE = ROOT / "results" / "qa_p3_docs.json"
TOL_ABS = 0.02       # 比值类（edge_cv / Δ）
TOL_REL = 0.005      # 比例类
res = []


def check(label, got, want, tol, unit="", note=""):
    ok = abs(got - want) <= tol
    res.append((ok, label, got, want, tol, unit, note))
    print("%s %-38s 实得 %s  期望 %s  (容差 %s)%s"
          % ("PASS" if ok else "**漂移**", label, fmt(got, unit), fmt(want, unit),
             fmt(tol, unit), ("  " + note) if note else ""))
    return ok


def fmt(v, unit):
    return ("%.1f%%" % v) if unit == "%" else ("%.3f" % v)


def main() -> int:
    doc = json.loads(CACHE.read_text(encoding="utf-8"))
    rows = doc["rows"]
    print("缓存 schema=%s n=%d\n" % (doc.get("schema"), len(rows)))

    # 1 / 2
    check("全池 edge_cv 中位", st.median([r["ecv"] for r in rows]), 0.408, TOL_ABS, note="plans/390")
    m12 = [r["ecv"] for r in rows if r["arm"] == "a_p12_v2"]
    check("机器 a_p12_v2 中位（n=%d）" % len(m12), st.median(m12) if m12 else -1, 0.385, TOL_ABS, note="plans/381")

    # 3 / 6
    O = [(G.edge_cv(BPS.clip(t, 680), SEPS), BS.feat(BPS.clip(t, 680))["S1"]) for t in BPS.human_anchors(40)]
    check("人类开篇 40 条 edge_cv 中位", st.median([x[0] for x in O]), 0.561, TOL_ABS, note="plans/381")
    hiO = [x[1] for x in O if x[0] >= FLOOR]
    check("人类开篇 ≥0.496 的 %d 条 S1 均" % len(hiO), st.mean(hiO), 44.44, 0.05, note="plans/393")

    # 4 / 5
    mids = []
    for name in HB.PEERS:
        kind, root = HB.PEERS[name]
        pairs = HB.load_files(root) if kind == "files" else HB.load_sections(root)
        for _, t in [p for p in pairs if len(K.hz(p[1])) >= 2000][:8]:
            mids.extend(windows(t))
    M = [(G.edge_cv(w, SEPS), K.rates(w)["S1"]) for w in mids]
    check("人类中段 %d 条 edge_cv 中位" % len(M), st.median([x[0] for x in M]), 0.551, TOL_ABS, note="plans/395")
    check("人类中段 S1 均", st.mean([x[1] for x in M]), 30.78, 0.05, note="plans/395")

    # 7
    n = len(rows)
    lenok = [r for r in rows if 600 <= r["len"] <= 900]
    clean = [r for r in lenok if r["C3"] == 0]
    strict = [r for r in clean if 39.13 <= r["O3c"] <= 78.26]
    check("长度门 %", 100 * len(lenok) / n, 51.9, TOL_REL * 100, "%", "plans/390")
    check("干净稿 %", 100 * len(clean) / n, 29.4, TOL_REL * 100, "%", "plans/390")
    check("严格 %", 100 * len(strict) / n, 11.1, TOL_REL * 100, "%", "plans/390")

    # 8
    hi = [r for r in rows if r["ecv"] >= FLOOR]
    check("高分组篇数", len(hi), 389, 1, note="plans/390")
    check("高分组占比 %", 100 * len(hi) / n, 4.39, TOL_REL * 100, "%", "plans/390")

    # 9 / 10 : 一维长度匹配（同 392）
    lo = [r for r in rows if r["ecv"] < FLOOR]
    P = []
    for scene in sorted({r["scene"] for r in hi}):
        cand = [r for r in lo if r["scene"] == scene]
        used = set()
        for h in sorted([r for r in hi if r["scene"] == scene], key=lambda r: r["len"]):
            best, bd = None, None
            for i, c in enumerate(cand):
                if id(c) in used or abs(c["len"] - h["len"]) > 40:
                    continue
                d = abs(c["len"] - h["len"])
                if bd is None or d < bd:
                    best, bd = i, d
            if best is not None:
                used.add(id(cand[best]))
                P.append((h, cand[best]))
    check("长度匹配对", len(P), 389, 2, note="plans/392")
    check("匹配后 S1 Δ", st.mean([h["S1"] - l["S1"] for h, l in P]), -7.371, 0.05, note="plans/392")
    check("匹配后 Bc Δ", st.mean([h["Bc"] - l["Bc"] for h, l in P]), 0.065, TOL_ABS, note="plans/392")

    # 11 : 二维匹配（同 393）
    P2 = []
    for scene in sorted({r["scene"] for r in hi}):
        cand = [r for r in lo if r["scene"] == scene]
        used = set()
        for h in sorted([r for r in hi if r["scene"] == scene], key=lambda r: r["len"]):
            best, bd = None, None
            for i, c in enumerate(cand):
                if id(c) in used or abs(c["n_sents"] - h["n_sents"]) > 2:
                    continue
                d = abs(c["len"] - h["len"]) + 3.0 * abs(c["n_sents"] - h["n_sents"])
                if d <= 46 and (bd is None or d < bd):
                    best, bd = i, d
            if best is not None:
                used.add(id(cand[best]))
                P2.append((h, cand[best]))
    check("二维匹配对", len(P2), 384, 2, note="plans/393")
    check("二维匹配后 S1 Δ", st.mean([h["S1"] - l["S1"] for h, l in P2]), -8.303, 0.05, note="plans/393")

    bad = [r for r in res if not r[0]]
    print("\n合计 %d 项，通过 %d，漂移 %d" % (len(res), len(res) - len(bad), len(bad)))
    if bad:
        print("漂移项：" + "；".join(b[1] for b in bad))
        return 2
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
