# -*- coding: utf-8 -*-
"""通用多臂面板（R4/R5 用）：一个批次里任意臂集合，输出标准七量。

七量：字数、句数、段数、引号字数占比、句长CV、D作者（Q0/D1 分层）、≥60字占比。
另给两个带判定：对白 [15,30]、句长 CV [0.60,0.88]。

用法：python code/analyze_arms.py r4
产出：results/<batch>_arms.json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "code"))

from batch import delta, check_ready                  # noqa: E402
from metrics import n_chars, sentences, paragraphs     # noqa: E402
from narrative_dims import narr_dims                   # noqa: E402
from dlg_share import quote_char_share                 # noqa: E402
from calibrate_stratum import build_pools, pct_of      # noqa: E402

RES = ROOT / "results"
BATCH = sys.argv[1] if len(sys.argv) > 1 else "r4"
BANDS = {"q": (15.0, 30.0), "cv": (0.60, 0.88)}

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main() -> int:
    d = RES / f"samples_{BATCH}"
    meta = json.loads((RES / f"prompts_{BATCH}" / "_meta.json").read_text(encoding="utf-8"))
    pools = build_pools()
    probs = check_ready(d)
    if probs:
        print(f"!! 契约问题：{probs}")
    rows, missing = [], []
    for stem, m in sorted(meta.items()):
        p = d / f"{stem}.md"
        if not p.exists():
            missing.append(stem)
            continue
        t = p.read_text(encoding="utf-8", errors="replace").strip()
        ls = [n_chars(s) for s in sentences(t) if n_chars(s) > 0]
        nd = narr_dims(t)
        s = "D1" if nd["dialogue_line_share"] >= 5 else "Q0"
        pool = pools[s]
        D = delta(t, pool["vocab"], pool["mu"], pool["sd"])
        rows.append({
            "stem": stem, "arm": m["arm"], "chars": n_chars(t), "sent": len(ls),
            "para": len(paragraphs(t)), "q": quote_char_share(t),
            "cv": round(st.pstdev(ls) / st.mean(ls), 3) if len(ls) > 2 else None,
            "mean": round(st.mean(ls), 2) if ls else None,
            "ge60": round(100 * sum(1 for v in ls if v >= 60) / len(ls), 1) if ls else None,
            "le6": round(100 * sum(1 for v in ls if v <= 6) / len(ls), 1) if ls else None,
            "stratum": s, "D": round(D, 3), "pct": pct_of(D, pool["scale"]),
        })
    if missing:
        print(f"!! 缺样本 {len(missing)}：{missing}")

    by = {}
    for r in rows:
        by.setdefault(r["arm"], []).append(r)

    print("=" * 104)
    print(f"批次 {BATCH}｜{len(rows)} 份｜契约 {'通过' if not probs else '未通过'}")
    print("=" * 104)
    print(f"{'臂':<4}{'n':>3}{'字数':>7}{'句':>4}{'段':>5}{'引号%':>8}{'带?':>5}"
          f"{'句长CV':>8}{'带?':>5}{'≥60%':>7}{'D中位':>8}{'D分位':>7}{'直观':>4}")
    arms_out = {}
    for arm in sorted(by):
        g = by[arm]
        med = {k: st.median([x[k] for x in g if x[k] is not None])
               for k in ("chars", "sent", "para", "q", "cv", "ge60", "D", "pct")}
        inq = "✓" if BANDS["q"][0] <= med["q"] <= BANDS["q"][1] else "✗"
        inc = "✓" if BANDS["cv"][0] <= med["cv"] <= BANDS["cv"][1] else "✗"
        arms_out[arm] = med
        print(f"{arm:<4}{len(g):>3}{med['chars']:>7.0f}{med['sent']:>4.0f}{med['para']:>5.0f}"
              f"{med['q']:>8.1f}{inq:>5}{med['cv']:>8.3f}{inc:>5}{med['ge60']:>7.1f}"
              f"{med['D']:>8.3f}{med['pct']:>7.1f}")
    best = min(arms_out, key=lambda a: arms_out[a]["D"]) if arms_out else None
    print(f"\nD 最低的臂：{best}（D {arms_out[best]['D']:.3f}，分位 {arms_out[best]['pct']:.1f}）"
          if best else "无数据")
    print(f"带：引号字数占比 {BANDS['q']}｜句长 CV {BANDS['cv']}")

    print(f"\n{'stem':<6}{'臂':<3}{'字数':>6}{'句':>4}{'段':>4}{'引号%':>7}{'句长CV':>8}"
          f"{'≥60%':>7}{'≤6%':>6}{'层':>4}{'D':>7}{'分位':>7}")
    for r in sorted(rows, key=lambda x: (x["arm"], x["stem"])):
        print(f"{r['stem']:<6}{r['arm']:<3}{r['chars']:>6}{r['sent']:>4}{r['para']:>4}"
              f"{r['q']:>7.1f}{(r['cv'] or 0):>8.3f}{(r['ge60'] or 0):>7.1f}"
              f"{(r['le6'] or 0):>6.1f}{r['stratum']:>4}{r['D']:>7.3f}{r['pct']:>7.1f}")

    p = RES / f"{BATCH}_arms.json"
    p.write_text(json.dumps({"batch": BATCH, "samples": rows, "arms": arms_out,
                             "best_D": best, "missing": missing}, ensure_ascii=False, indent=1),
                 encoding="utf-8")
    print(f"\n写入 {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
