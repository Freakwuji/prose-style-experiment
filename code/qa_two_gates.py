"""双记分板 + 顶针尺度量（`plans/305` 之后的标准报法）。

对每个臂输出：
  · 端到端严格率（长度门 ∧ C3==0 ∧ O3c∈带）—— 交付口径
  · 纯内容严格率（条件于 600–900 字）—— 与人类 42.9% 可比的口径
  · P0（零顶针率）/ λ（每千分句顶针率）/ 中位字数 —— 三者一起才允许解读顶针
零调用。

用法：
    python -X utf8 code/qa_two_gates.py --tag a_p24_s4_d4 --tag a_p24_s4_nd
    python -X utf8 code/qa_two_gates.py --tag a_p24_s4_d4 --human
"""

from __future__ import annotations

import argparse
import json
import math
import os
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import qa_metrics as Q  # noqa: E402

O3C_LO, O3C_HI = 39.1, 78.3
HUMAN_JSON = os.path.join(Q.ROOT, "results", "qa_human_strict.json")
# 人类参考（plans/304/305，n=399 定长 700 窗）
HUMAN = {"e2e": 42.9, "content": 42.9, "P0": 76.7, "lam": 5.5, "med": 720, "O3c": 49.2}


def stats(tag: str) -> dict | None:
    r = Q.load(tag)
    if not r:
        return None
    n = len(r)
    gate = [x for x in r if 600 <= x["len"] <= 900]
    strict = [x for x in gate if x["C3"] == 0 and O3C_LO <= x["O3c"] <= O3C_HI]
    med = st.median([x["len"] for x in r])
    p0 = sum(1 for x in gate if x["C3"] == 0) / len(gate) if gate else float("nan")
    m = med / 15.0
    lam = -math.log(p0) / m * 1000 if gate and p0 > 0 else float("nan")
    return {
        "tag": tag,
        "n": n,
        "len_ok": 100 * len(gate) / n,
        "over900": 100 * sum(1 for x in r if x["len"] > 900) / n,
        "under600": 100 * sum(1 for x in r if x["len"] < 600) / n,
        "med": med,
        "e2e": 100 * len(strict) / n,
        "content": 100 * len(strict) / len(gate) if gate else float("nan"),
        "P0": 100 * p0,
        "lam": lam,
        "O3c": st.mean([x["O3c"] for x in r]),
        "n_gate": len(gate),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", action="append", required=True)
    ap.add_argument("--human", action="store_true", help="附人类参照行（plans/304/305）")
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    rows = [s for s in (stats(t) for t in a.tag) if s]
    if a.human:
        rows.insert(0, {"tag": "**人类参照**", **HUMAN, "n": 399, "len_ok": 100.0,
                        "over900": 0.0, "under600": 0.0, "n_gate": 399})
    print("%-22s %5s %8s %7s %7s %7s %8s %7s %7s %7s" % (
        "臂", "n", "长度门", "<600", ">900", "中位", "端到端", "纯内容", "P0", "λ"))
    for r in rows:
        print("%-22s %5d %7.1f%% %6.1f%% %6.1f%% %7.0f %7.1f%% %7.1f%% %6.1f%% %7.1f" % (
            r["tag"], r["n"], r["len_ok"], r["under600"], r["over900"], r["med"],
            r["e2e"], r["content"], r["P0"], r["lam"]))
    print("\n口径：端到端=长度门∧C3==0∧O3c∈[39.1,78.3]；纯内容=条件于 600–900；"
          "λ 用该臂中位字数估算每千分句顶针率（plans/305 §二）。")
    if a.json:
        name = a.json
        if not name.endswith(".json"):
            name += ".json"
        if not os.path.isabs(name) and os.sep not in name and "/" not in name:
            name = os.path.join(Q.ROOT, "results", name)
        elif not os.path.isabs(name):
            name = os.path.join(Q.ROOT, name)
        json.dump(rows, open(name, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("→ %s" % name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
