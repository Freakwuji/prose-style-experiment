# -*- coding: utf-8 -*-
"""qa_p28_decide —— P28（`lenchk`）判决面板：一次算完 `plans/316` 的 W1′/W2′/W3′/W6。

**只读**，零调用。推断复用 `qa_compare` 的 `boot_ci` / `wilson`（同 seed=20261205 ⇒ 可复现）。

为什么要单独一个脚本：判决涉及
  · 每条臂的中位/SD/长度门/`<600`/`>900`/`P0`/`C3`/`O3c`；
  · 该臂 SD 下长度门的**理论上限 cap**（`plans/267` #39 / `plans/316` §四½）；
  · 处理臂 vs 对照臂的 Δ中位（bootstrap CI）与 Δ长度门（Wilson + MDE）；
  · W1′/W2′ 要求"中位差 CI 不含 0 **且** 中位落进 [700,850]"；
临场手算容易把口径（`qa_metrics.len` 与实字数）或判据（绝对 vs 相对）搞混，所以固化。

用法：
  python -X utf8 code/qa_p28_decide.py                     # 用默认臂名
  python -X utf8 code/qa_p28_decide.py --json qa_p28_decide
"""
from __future__ import annotations

import argparse
import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_metrics as Q            # noqa: E402
from qa_compare import boot_ci, wilson   # noqa: E402  同 seed、同口径

BAND = (700, 850)          # plans/316 §四½ 的 W1′/W2′ 目标带
GATE_DELTA = 18.0          # W3′：相对差 ≥ +18pp（n=120 的率 MDE）

ARMS = {
    "base":   "a_p28_s4_base",
    "null":   "a_p28_s4_null",
    "nd_chk": "a_p28_s4_nd_chk",
    "d4base": "a_p28_s4_d4base",
    "d4_chk": "a_p28_s4_d4_chk",
}


def _phi(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def cap(sd: float) -> float:
    """该 SD 下长度门的理论上限：max_m P(600<=len<=900)，m 为均值。"""
    if sd <= 0:
        return 1.0
    return max(_phi((900 - m) / sd) - _phi((600 - m) / sd) for m in range(560, 940, 5))


def panel(tag: str) -> dict | None:
    rows = Q.load(tag)
    if not rows:
        return None
    L = [r["len"] for r in rows]
    n = len(L)
    sd = st.pstdev(L) if n > 1 else 0.0
    inband = [r for r in rows if 600 <= r["len"] <= 900]
    p0 = (sum(1 for r in inband if r["C3"] == 0) / len(inband)) if inband else float("nan")
    return {
        "tag": tag, "n": n, "med": st.median(L), "sd": sd,
        "cap": cap(sd),
        "gate": sum(1 for x in L if 600 <= x <= 900) / n,
        "lt600": sum(1 for x in L if x < 600) / n,
        "gt900": sum(1 for x in L if x > 900) / n,
        "p0": p0,
        "c3": st.median([r["C3"] for r in rows]),
        "o3c": st.median([r["O3c"] for r in rows]),
    }


def diff(a_tag: str, b_tag: str) -> dict | None:
    A, B = Q.load(a_tag), Q.load(b_tag)
    if not A or not B:
        return None
    xs, ys = Q.col(A, "len"), Q.col(B, "len")
    lo, hi = boot_ci(xs, ys)
    n = min(len(xs), len(ys))
    # 差的中位 SE = sqrt(v1/n1 + v2/n2)；早先版本把两臂方差相加成 SD 后又乘 sqrt(2/n)，
    # 等于多乘一次 √2（MDE 高估 41%）。2026-12-06 04:10 修正，见 plans/320 §十。
    mde = 2.8 * math.sqrt(st.pstdev(xs) ** 2 / len(xs) + st.pstdev(ys) ** 2 / len(ys))
    ka = sum(1 for x in xs if 600 <= x <= 900)
    kb = sum(1 for x in ys if 600 <= x <= 900)
    pa, pb = ka / len(xs), kb / len(ys)
    r_mde = 2.8 * math.sqrt(((pa * (1 - pa) + pb * (1 - pb)) / 2) * 2 / n)
    return {"a": a_tag, "b": b_tag, "n": n,
            "dmed": st.median(xs) - st.median(ys), "ci": [lo, hi], "mde_med": mde,
            "med_a": st.median(xs),
            "dgate_pp": (pa - pb) * 100, "gate_a": pa, "gate_b": pb,
            "mde_gate_pp": r_mde * 100}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    out: dict = {"arms": {}, "pairs": {}}

    print("== 每条臂的读数（`len` = `qa_metrics` 口径的汉字数）")
    print("%-8s %4s %7s %7s %7s %8s %7s %6s %7s %7s"
          % ("臂", "n", "中位", "SD", "cap", "门", "<600", ">900", "P0", "C3中位"))
    for name, tag in ARMS.items():
        r = panel(tag)
        if not r:
            print("%-8s %s" % (name, "无文件"))
            continue
        out["arms"][name] = r
        print("%-8s %4d %7.0f %7.1f %6.1f%% %7.1f%% %6.1f%% %6.1f%% %6.1f%% %7.2f"
              % (name, r["n"], r["med"], r["sd"], r["cap"] * 100, r["gate"] * 100,
                 r["lt600"] * 100, r["gt900"] * 100, r["p0"] * 100, r["c3"]))

    print()
    print("== W1′/W2′：Δ中位 CI 不含 0 且处理臂中位落进 [%d,%d]" % BAND)
    for label, ta, tb in (("W1′ nd_chk − null", ARMS["nd_chk"], ARMS["null"]),
                          ("W1″ nd_chk − base", ARMS["nd_chk"], ARMS["base"]),
                          ("W2′ d4_chk − d4base", ARMS["d4_chk"], ARMS["d4base"]),
                          ("W3′ 门 nd_chk − null", ARMS["nd_chk"], ARMS["null"]),
                          ("W3′ 门 d4_chk − d4base", ARMS["d4_chk"], ARMS["d4base"])):
        d = diff(ta, tb)
        if not d:
            print("%-22s 缺稿" % label)
            continue
        out["pairs"][label] = d
        ci_excl = d["ci"][0] > 0 or d["ci"][1] < 0
        inb = BAND[0] <= d["med_a"] <= BAND[1]
        if label.startswith("W3"):
            # W3′ 只看率差，不重复打印中位行（中位口径见上面的 W1′/W2′）
            over = d["dgate_pp"] >= GATE_DELTA
            print("%-22s n=%3d  Δ门 %+6.1fpp  MDE %5.1fpp  门槛 +%.0fpp ⇒ %s"
                  % (label, d["n"], d["dgate_pp"], d["mde_gate_pp"], GATE_DELTA,
                     "过" if over else "未过"))
            continue
        print("%-22s n=%3d  Δ中位 %+7.1f  中位A %6.0f  CI[%+7.1f,%+7.1f]  MDE %5.1f  %s  在带=%s"
              % (label, d["n"], d["dmed"], d["med_a"], d["ci"][0], d["ci"][1],
                 d["mde_med"], "CI排除0" if ci_excl else "CI含0", "是" if inb else "否"))

    print()
    print("== W6：实测门 / 该 SD 下 cap（1.00 = 已经把离散度用尽，抬不动了）")
    for name, r in out["arms"].items():
        ratio = r["gate"] / r["cap"] if r["cap"] else float("nan")
        print("  %-8s 门 %5.1f%%  cap %5.1f%%  比值 %.2f  %s"
              % (name, r["gate"] * 100, r["cap"] * 100, ratio,
                 "离散度已用尽" if ratio > 0.9 else ("中心未到位" if ratio < 0.7 else "居中")))

    if a.json:
        p = Path(a.json)
        if p.suffix != ".json":
            p = ROOT / "results" / (p.name + ".json")
        p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print("\n落盘：%s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
