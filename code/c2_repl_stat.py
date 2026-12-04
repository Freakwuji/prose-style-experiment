# -*- coding: utf-8 -*-
"""C2 复现的汇总与判据（判据见 plans/185，写于新批数字之前）。

读三批（gen_v6/c2、gen_v7/c2b、gen_v7/c2c），用 score_texts.score 同一口径打分，
报每批均值 + 三批判据 P1/P2/P3。

用法：
  python -X utf8 code/c2_repl_stat.py
  python -X utf8 code/c2_repl_stat.py --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import score_texts as S   # noqa: E402

R = ROOT / "results"
BATCHES = [("c2", R / "gen_v6" / "c2"),
           ("c2b", R / "gen_v7" / "c2b"),
           ("c2c", R / "gen_v7" / "c2c")]
# c2d：同一套配额但**取消标点上限**、要求不切句（见 plans/185 §六）。
# 它不参与 P1–P3 判定，单独报。
EXTRA = [("c2d", R / "gen_v7" / "c2d")]
CTRL = {"b2": 9.72, "b3": 9.09}          # 未用回访表的两批（plans/182）
NOISE = 2.559                             # A5 中性改写 b4 最大极差（plans/183）
KEYS = ["b4", "punct", "sent", "p90", "long_share", "para",
        "dial", "quotes", "clause_per_1000"]


def batch(dirp: Path) -> dict | None:
    files = sorted(p for p in dirp.glob("s*.md") if p.is_file())
    if not files:
        return None
    rows = {p.name: S.score(p.read_text(encoding="utf-8")) for p in files}
    agg = {k: st.mean([r[k] for r in rows.values()]) for k in KEYS}
    agg["n"] = len(files)
    agg["per_file_b4"] = {k: round(v["b4"], 3) for k, v in rows.items()}
    return agg


def main() -> int:
    H, M = S.base("human"), S.base("machine")
    got = {}
    for name, d in BATCHES + EXTRA:
        a = batch(d)
        if a is None:
            print("缺批：%s（%s）" % (name, d))
            return 1
        got[name] = a
    ALL = BATCHES + EXTRA

    print("\n   %-16s %8s %8s" % ("指标", "人类", "机器"), end="")
    for name, _ in ALL:
        print(" %8s" % name, end="")
    print()
    for k in KEYS:
        print("   %-16s %8.3f %8.3f" % (k, H[k], M[k]), end="")
        for name, _ in ALL:
            print(" %8.3f" % got[name][k], end="")
        print()
    print("   （c2d 不参与 P1–P3 判定，见 plans/185 §六）")

    b4 = [got[n]["b4"] for n, _ in BATCHES]
    spread = max(b4) - min(b4)
    p1 = spread <= NOISE
    p2 = all(8.0 <= x <= 9.0 for x in b4)
    p3 = all(x < CTRL["b3"] for x in b4)
    print("\n   b4 三批：%s ｜ 均值 %.3f ｜ 极差 %.3f（噪声上限 %.3f）"
          % (" / ".join("%.2f" % x for x in b4), st.mean(b4), spread, NOISE))
    print("   未用回访表对照：b2 %.2f ｜ b3 %.2f" % (CTRL["b2"], CTRL["b3"]))
    print("\n   P1 稳定性（极差≤%.2f）      : %s  (极差 %.3f)"
          % (NOISE, "PASS" if p1 else "FAIL", spread))
    print("   P2 位置（三批全在 8.0–9.0）  : %s  (%s)"
          % ("PASS" if p2 else "FAIL", " / ".join("%.2f" % x for x in b4)))
    print("   P3 对照（三批全<%.2f）      : %s" % (CTRL["b3"], "PASS" if p3 else "FAIL"))

    if p1 and p2 and p3:
        verdict = "回访表稳定有效"
    elif p1 and p2:
        verdict = "可要求，但非效应（未优于对照）"
    else:
        verdict = "未成立/未复现"
    print("\n   判定：%s" % verdict)

    # ---- c2d：同配额、无标点上限、不切句（不参与 P1–P3）----
    d4 = got["c2d"]
    four = [got[n]["b4"] for n, _ in BATCHES] + [d4["b4"]]
    print("\n   【追加批 c2d】同配额但取消标点上限、不切句：")
    print("     b4 %.3f ｜ 句长 %.2f（c2 %.2f / c2b %.2f / c2c %.2f）｜ 标点 %.3f"
          % (d4["b4"], d4["sent"], got["c2"]["sent"], got["c2b"]["sent"],
             got["c2c"]["sent"], d4["punct"]))
    print("     四批（含 c2d）b4：%s ｜ 极差 %.3f"
          % (" / ".join("%.2f" % x for x in four), max(four) - min(four)))
    ta = [got[n]["b4"] for n in ("c2", "c2d")]      # 两个未切句的批
    print("     只取未切句的两批（c2 / c2d）：%s ｜ 极差 %.3f"
          % (" / ".join("%.2f" % x for x in ta), max(ta) - min(ta)))

    for name, _ in ALL:
        print("   %-4s 逐篇 b4：%s" % (name, got[name]["per_file_b4"]))

    if "--json" in sys.argv:
        out = {"batches": got, "human": H, "machine": M, "ctrl": CTRL,
               "noise": NOISE,
               "P1": p1, "P2": p2, "P3": p3, "verdict": verdict,
               "b4_spread": spread,
               "c2d_note": "同配额但取消标点上限、不切句；不参与 P1-P3",
               "c2_c2d_spread": max(ta) - min(ta)}
        p = R / "c2_repl.json"
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                     encoding="utf-8", newline="")
        print("\n→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
