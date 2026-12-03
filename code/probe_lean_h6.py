# -*- coding: utf-8 -*-
"""5 轴精简分能不能复现 h6 的人评？（plans/75 的建议需要一次独立核对）

`plans/75` §3 建议把主指标从「14 轴计数」换成「5 轴精简分」。但那个结论来自
「机器 vs 真人节选」的分离度，**没有人评对照**。这里用 h6 的 28 条真实判断做一次外部检验：

- 5 轴 = sent_cv、para_end_cv、para_end_pron%、short4_pct、three_short（H 带在带根数 0–5）；
- 对 h6 的 8 段文本算精简分，逐对比较，看是否复现人评方向（p1/p2 人类胜，p3/p4 无方向）；
- 同时报「14 轴 + 顶针闸」的判决（plans/76 口径）作为对照。

注意样本极小（4 对），只作方向性核对，不做显著性。

用法：python -X utf8 code/probe_lean_h6.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G              # noqa: E402
from probe_anad_vf import rate_vf  # noqa: E402

LEAN = ["sent_cv", "para_end_cv", "para_end_pron%", "short4_pct", "three_short"]
GATE = json.loads((ROOT / "results" / "gate.json").read_text(encoding="utf-8"))
H = GATE["bands"]["H"]["stats"]
ANAD_THR = 3.5

HUMAN = {"p1": {"R101": 1, "人类": 5}, "p2": {"R101": 1, "人类": 5},
         "p3": {"R101": 4, "N4": 3}, "p4": {"R101": 2, "N4": 5}}


def lean_score(text: str) -> int:
    ax = G.axes(text) or {}
    return sum(1 for k in LEAN if H[k]["p10"] <= ax.get(k, -1e9) <= H[k]["p90"])


def main() -> int:
    spec = json.loads((ROOT / "results" / "eval_specs" / "h6.json").read_text(encoding="utf-8"))
    keys = json.loads((ROOT / "results" / "eval_keys" / "h6.json").read_text(encoding="utf-8"))

    print("%-3s %-6s %6s %8s %8s %s" % ("组", "臂", "汉字", "精简分", "词级顶针", "人评票"))
    rows = {}
    for p in spec["pairs"]:
        pid = p["id"]
        rows[pid] = {}
        for s in ("a", "b"):
            t = p[s]["text"] if "text" in p[s] else (ROOT / p[s]["file"]).read_text(
                encoding="utf-8", errors="replace")
            arm = keys[pid][s]
            ls = lean_score(t)
            rows[pid][s] = (arm, ls, round(rate_vf(t), 2))
            votes = HUMAN[pid].get(arm, 0)
            print("%-3s %-6s %6d %7d/5 %8.2f %6d" % (pid, arm, len(G.CJK.findall(t)), ls,
                                                     rows[pid][s][2], votes))

    print("\n逐对比较：")
    n_ok = n_dec = 0
    for pid in keys:
        A, B = rows[pid]["a"], rows[pid]["b"]
        pick = A[0] if A[1] > B[1] else (B[0] if B[1] > A[1] else "平")
        hum = HUMAN[pid]
        hwin = max(hum, key=hum.get)
        tie = len(set(hum.values())) == 1
        if pick == "平" or tie:
            verdict = "无方向"
        else:
            verdict = "✅" if pick == hwin else "❌"
            n_dec += 1
            n_ok += 1 if verdict == "✅" else 0
        print("  %-3s 精简分 选 %-6s｜人评 选 %-6s %s" % (pid, pick, hwin, verdict))

    print("\n可判对数 %d，精简分判对 %d" % (n_dec, n_ok))
    print("对照：14 轴+顶针闸（plans/76）在 p1/p2 判对，p3 偏 N4、p4 偏 N4")
    print("\n读法：4 对样本只能看方向；若精简分在 p3/p4（人评打平）也硬判出方向，说明它更敏感但也更爱下结论。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
