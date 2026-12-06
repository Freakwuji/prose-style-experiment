# -*- coding: utf-8 -*-
"""全部臂的拒绝采样前沿：**拿到一件可用稿要花几次生成**（只读 JSON，零调用）。

`plans/327` 只对两条臂算过这件事；本脚本对全池算，并自动检测它记下的那个陷阱。

定义（沿用 `plans/327`）：
  p    = 单次生成通过某判据的概率
  F(k) = 1−(1−p)^k          挑 k 篇里至少一篇合格的概率
  真实成本 = k / F(k)       每件**成品**平均要生成几篇

陷阱（`plans/327` §）：在门/干净稿上筛选会**改变被接受稿子的其它轴**——
  例：按长度门筛之后，带内稿的 `C3` 中位 10.81、带外 0.00。
  故本脚本对每条臂同时报「被接受子集的 `C3` 中位」与「`O3c` 中位」，
  用来发现"筛出来的其实不是你要的稿子"。

用法：
  python -X utf8 code/qa_frontier_all.py --min 100 --k 4 --crit strict
  --crit 取 strict / clean；--k 是抽样次数
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

H_O3C = 55.9
LO, HI = 0.7 * H_O3C, 1.4 * H_O3C


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, default=100)
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--crit", default="strict", choices=["strict", "clean", "gate"])
    a = ap.parse_args()

    p = ROOT / "results" / "qa_arm_features.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    F = doc["fields"]

    rows = []
    for tag, arm in doc["arms"].items():
        rec = [dict(zip(F, r)) for r in arm["rows"]]
        if len(rec) < a.min:
            continue
        n = len(rec)
        gate_i = [i for i, r in enumerate(rec) if 600 <= r["len"] <= 900]
        clean_i = [i for i in gate_i if rec[i]["C3"] == 0]
        strict_i = [i for i in clean_i if LO <= rec[i]["O3c"] <= HI]
        acc_i = strict_i if a.crit == "strict" else (clean_i if a.crit == "clean" else gate_i)
        out_i = [i for i in range(n) if i not in set(acc_i)]
        rate = len(acc_i) / n
        Fk = 1 - (1 - rate) ** a.k if rate < 1 else 1.0
        cost = a.k / Fk if Fk > 0 else float("inf")
        rows.append(dict(
            tag=tag, n=n,
            p_gate=100 * len(gate_i) / n, p_clean=100 * len(clean_i) / n, p_strict=100 * len(strict_i) / n,
            rate=rate, Fk=Fk, cost=cost, k_acc=len(acc_i),
            c3_in=st.median([rec[i]["C3"] for i in acc_i]) if acc_i else None,
            c3_out=st.median([rec[i]["C3"] for i in out_i]) if out_i else None,
            o3c_in=st.median([rec[i]["O3c"] for i in acc_i]) if acc_i else None,
        ))

    rows.sort(key=lambda r: (r["cost"], -r["p_strict"]))
    print("判据=%s　k=%d　臂数=%d（n≥%d）\n" % (a.crit, a.k, len(rows), a.min))
    print("%-24s %4s %7s %7s %8s %7s %7s %8s"
          % ("臂", "n", "单篇%", "F(k)%", "成本/件", "接受C3", "接受O3c", "接受篇数"))
    for r in rows[:15]:
        print("%-24s %4d %7.1f %7.1f %8.2f %7s %7s %8d"
              % (r["tag"], r["n"], 100 * r["rate"], 100 * r["Fk"], r["cost"],
                 "%.1f" % r["c3_in"] if r["c3_in"] is not None else "—",
                 "%.1f" % r["o3c_in"] if r["o3c_in"] is not None else "—",
                 r["k_acc"]))

    if rows:
        best = rows[0]
        print("\n最省：%s　成本 %.2f 篇/件（单篇合格 %.1f%%）" % (best["tag"], best["cost"], 100 * best["rate"]))
        med = st.median([r["cost"] for r in rows if r["cost"] != float("inf")])
        print("全池成本中位：%.2f 篇/件" % med)

    # 陷阱检测：接受子集的 C3 中位是否被抬起来
    traps = [r for r in rows if r["c3_in"] not in (None, 0) and r["c3_in"] >= 1.0]
    print("\n陷阱检测（接受子集里 `C3` 中位 ≥1 ⇒ 筛出来的是「带着顶针」的稿子）：%d 条" % len(traps))
    for r in traps[:8]:
        print("  %-24s 接受C3中位 %5.2f（判据=%s）" % (r["tag"], r["c3_in"], a.crit))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

