# -*- coding: utf-8 -*-
"""v5 配方的新鲜种子复现检验。

假设（可判伪）：同一配方（conn2 四段流水线）+ 同一套距离择优，在**没参与过调参的抽样**上，
   选出的 25 份仍给出 O3c ≥ 46、C2 ≥ 105、C ≤ 2.2、Bc ≤ 2.4、ci ∈ [52, 66] 的中位。
判伪条件：任一项越界（则 v5 属于「挑出来的」，不能当配方宣传）。

用法：
  python -X utf8 code/repl_v5.py --dirs r60e_pipe            # 复现批（流水线产物）
  python -X utf8 code/repl_v5.py --dirs v4,v4b,v4c --tag v5  # 原始批（对照组，可选）
"""
import argparse
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K            # noqa: E402
import cue_detect as C          # noqa: E402
import defect_axes as D         # noqa: E402
from check_rounds import ci_rate   # noqa: E402
from defect_axes import hz      # noqa: E402

H = {"O3c": 55.9, "O3": 636.2, "S1": 40.0, "C2": 128.1, "C": 1.39, "Bc": 1.99, "ci": 58.3}
W = {"O3c": 1.0, "O3": 0.6, "S1": 0.5, "C2": 1.0, "C": 1.0, "Bc": 0.8, "ci": 1.0}
BOUND = {"O3c": (46, 99), "C2": (105, 999), "C": (0, 2.2), "Bc": (0, 2.4), "ci": (52, 66)}


def feat(t: str) -> dict:
    g = lambda k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)  # noqa: E731
    ss = K.split_sents(t)
    return {"O3c": K.char_overlap("".join(ss[:20]))["O3c"] if len(ss) >= 20 else K.char_overlap(t)["O3c"],
            "O3": K.rates(t)["O3"], "S1": K.rates(t)["S1"], "C2": g("C2"), "C3": g("C3"),
            "C": D.rates(t)["C"], "Bc": D.rates(t)["Bc"], "ci": ci_rate(t), "len": len(hz(t))}


def dist(f: dict) -> float:
    return sum(W[k] * abs(f[k] - H[k]) / H[k] for k in H)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dirs", default="v4,v4b,v4c")
    ap.add_argument("--tag", default="repl")
    ap.add_argument("--per", type=int, default=5)
    ap.add_argument("--bc", type=float, default=2.6, help="Bc 上限（筛选）")
    ap.add_argument("--cilo", type=float, default=50.0)
    ap.add_argument("--cihi", type=float, default=68.0)
    a = ap.parse_args()

    rows = []
    for tag in [x for x in a.dirs.split(",") if x]:
        d = ROOT / "results" / "pool_n19" / tag
        if not d.is_dir():
            print("（跳过，无此目录）", tag)
            continue
        for p in sorted(d.glob("s*c*.md")):
            t = p.read_text(encoding="utf-8-sig")
            f = feat(t)
            if f["C3"] != 0 or f["len"] < 600 or f["Bc"] > a.bc or not (a.cilo <= f["ci"] <= a.cihi):
                continue
            rows.append((tag, p.name, p.name[1], t, f))

    print("候选（C3=0 / ≥600 字 / Bc≤2.6 / ci 50–68）：%d 份" % len(rows))
    print("各场景：", {s: sum(1 for r in rows if r[2] == s) for s in "12345"})

    picked = []
    for s in "12345":
        pool = sorted([r for r in rows if r[2] == s], key=lambda r: dist(r[4]))
        picked += pool[: a.per]

    m = lambda k: st.median([r[4][k] for r in picked])  # noqa: E731
    got = {k: m(k) for k in H}
    print("\n%s 成品 n=%d ｜ O3c %.1f  O3 %.0f  S1 %.1f  C2 %.0f  C %.2f  Bc %.2f  ci %.1f  len %d"
          % (a.tag, len(picked), got["O3c"], got["O3"], got["S1"], got["C2"], got["C"],
             got["Bc"], got["ci"], m("len")))
    ok = True
    for k, (lo, hi) in BOUND.items():
        hit = lo <= got[k] <= hi
        ok &= hit
        print("   %-4s %7.2f  判据 [%.0f, %.0f]  %s" % (k, got[k], lo, hi, "✓" if hit else "✗ 越界"))
    print("\n复现结论：%s" % ("通过（配方可外推）" if ok else "未通过（v5 是挑出来的）"))

    od = ROOT / "results" / "band_pool" / ("v5_%s" % a.tag)
    od.mkdir(parents=True, exist_ok=True)
    for f in od.glob("*.md"):
        f.unlink()
    for tag, name, _s, t, _f in picked:
        (od / ("%s__%s" % (tag, name))).write_text(t, encoding="utf-8")
    json.dump([{"tag": r[0], "file": r[1], "scene": r[2], "dist": round(dist(r[4]), 3),
                **{k: round(v, 2) for k, v in r[4].items()}} for r in picked],
              open(od.parent / ("v5_%s_scores.json" % a.tag), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("→ %s" % od)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
