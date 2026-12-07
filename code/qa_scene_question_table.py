# -*- coding: utf-8 -*-
"""`plans/483`：补上「每场景一题」缺口——同场景多题面的 `state`@1200 基线表 + 方差分解。"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS      # noqa: E402

EDGE_LO, EDGE_HI = 39.13, 78.26
# (场景, 题面, tag) —— 全部 state@1200、n=120
ARMS = [
    (1, "原题", "a_p34_s1_base"),
    (1, "第二题", "a_q2_s1_c"),
    (2, "原题", "a_p17_s2_base"),
    (2, "第二题", "a_q5_s2_c"),
    (3, "原题", "a_p18_s3_base"),
    (3, "第二题", "a_q4_s3_c"),
    (3, "第三题", "a_q5_s3_c12"),
    (3, "第五题", "a_q5_s3_c12_q5"),
    (4, "原题", "a_p13_s4_base"),
    (4, "第三题", "a_q3_s4_c"),
]


def stat(sc, tag):
    d = ROOT / "results" / "pool_n19" / tag
    files = sorted(d.glob("s%dc*.md" % sc))
    if not files:
        return None
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in files]
    n = len(rows)
    clean = [r for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0]
    strict = [r for r in clean if EDGE_LO <= r["O3c"] <= EDGE_HI]
    return {"n": n, "med": st.median([r["len"] for r in rows]),
            "c3": sum(1 for r in rows if r["C3"] != 0) / n,
            "clean": len(clean) / n, "strict": len(strict) / n}


def main() -> int:
    rows = []
    print("%-4s %-6s %-22s %4s %7s %7s %8s %8s" % ("场景", "题面", "tag", "n", "中位", "C3", "干净稿", "严格率"))
    for sc, q, tag in ARMS:
        r = stat(sc, tag)
        if r is None:
            print("%-4d %-6s %-22s （缺）" % (sc, q, tag))
            continue
        rows.append((sc, q, tag, r))
        print("%-4d %-6s %-22s %4d %7.1f %6.1f%% %7.1f%% %7.1f%%"
              % (sc, q, tag, r["n"], r["med"], 100 * r["c3"], 100 * r["clean"], 100 * r["strict"]))

    for key, name in (("strict", "严格率"), ("clean", "干净稿"), ("c3", "C3")):
        print("\n===== %s 的方差分解 =====" % name)
        per = {}
        for sc, _q, _t, r in rows:
            per.setdefault(sc, []).append(r[key])
        means = {sc: st.mean(v) for sc, v in per.items()}
        for sc in sorted(per):
            v = per[sc]
            print("s%d：n_题面=%d  值 %s  **场景内极差 %.1fpp**  均值 %.1f%%"
                  % (sc, len(v), "/".join("%.1f" % (100 * x) for x in v),
                     100 * (max(v) - min(v)), 100 * means[sc]))
        w = max(max(v) - min(v) for v in per.values())
        b = max(means.values()) - min(means.values())
        print("⇒ **场景内题面极差最大 %.1fpp**（%s） vs **场景间均值极差 %.1fpp**（%s）"
              % (100 * w, "s3" if w == max(max(v) - min(v) for v in per.values()) else "?",
                 100 * b, "s3" if b == max(means.values()) - min(means.values()) else "?"))
        print("⇒ 结论：%s" % ("**题面方差 > 场景方差**" if w > b else "场景方差 ≥ 题面方差"))

    out = [{"scene": sc, "question": q, "tag": t, **r} for sc, q, t, r in rows]
    (ROOT / "results" / "qa_scene_question_table.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_scene_question_table.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
