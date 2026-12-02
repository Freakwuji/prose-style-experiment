# -*- coding: utf-8 -*-
"""R36（零 API）：把七种读数汇总成仪器对照表，并算位置校正后的效应与 CI。

输出 results/synthesis_r56.json + 控制台表格。
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from scipy.stats import binomtest, wilcoxon  # noqa: E402

P50 = ROOT / "results" / "program_r50.json"
P51 = ROOT / "results" / "program_r51.json"
OUT = ROOT / "results" / "synthesis_r56.json"


def wilson(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    z = 1.96
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))["data"] if p.exists() else {}


def corrected(records: dict, left_key="pick", flag="left_is_A") -> dict:
    aw = an = bw = bn = 0
    for k, v in records.items():
        if k == "summary" or not isinstance(v, dict):
            continue
        p = v.get(left_key)
        if p not in ("A", "B"):
            continue
        left_is_A = v.get(flag, True)
        left_won = (p == "A") if left_is_A else (p == "B")
        if left_is_A:
            an += 1
            aw += left_won
        else:
            bn += 1
            bw += left_won
    est = (((aw / an) if an else 0) + ((bw / bn) if bn else 0)) / ((bool(an) + bool(bn)) or 1)
    n = an + bn
    lo, hi = wilson(int(round(est * n)), n) if n else (0, 0)
    p = binomtest(int(round(est * n)), n, .5).pvalue if n else 1.0
    return {"A位": [aw, an], "B位": [bw, bn], "校正胜率": est, "n": n,
            "CI": [lo, hi], "p": p}


def main() -> int:
    d50, d51 = load(P50), load(P51)
    res: dict = {}

    r28 = d50.get("R28", {}).get("summary", {})
    res["R28_位置偏置_cvt"] = r28

    res["R29_d vs q_48窗口"] = corrected(d50.get("R29", {}), flag="d_is_A")
    res["R30_c vs t_48窗口"] = corrected(d51.get("R30", {}))

    frames = {}
    for f in ("F1", "F2", "F3", "F4"):
        recs = {k: v for k, v in d51.get("R31", {}).items() if f in k and isinstance(v, dict)}
        aw = an = bw = bn = 0
        for k, v in recs.items():
            if v.get("pick") not in ("A", "B"):
                continue
            won = (v["pick"] == "A") if v["c_is_A"] else (v["pick"] == "B")
            if v["c_is_A"]:
                an += 1; aw += won
            else:
                bn += 1; bw += won
        frames[f] = {"A位": [aw, an], "B位": [bw, bn], "n": an + bn}
    res["R31_问句构造"] = frames

    # 量表
    rt = d51.get("R32", {})
    rating = {}
    for arm in ("real", "c", "t", "d", "q"):
        v = sorted(x for k, x in rt.items() if k.startswith(arm + "|") and isinstance(x, (int, float)))
        if v:
            rating[arm] = {"n": len(v), "中位": v[len(v) // 2], "均值": round(sum(v) / len(v), 1)}
    res["R32_量表"] = rating

    # 句级
    sv = {}
    for arm in ("c", "t"):
        vals = [x for k, x in d51.get("R33", {}).items() if k.split("|")[1] == arm and x in ("AI", "人类")]
        if vals:
            ai = sum(1 for x in vals if x == "AI")
            sv[arm] = {"AI率": ai / len(vals), "n": len(vals)}
    res["R33_句级"] = sv

    # 第二判者
    r34 = {}
    for tag in ("dq", "ct"):
        recs = {k: v for k, v in d51.get("R34", {}).items() if k.startswith(tag + "|") and isinstance(v, dict)}
        r34[tag] = corrected(recs)
    res["R34_第二判者"] = r34

    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

    print("=== R36 仪器对照总表（臂间比较）===")
    print(f"{'读数':<26}{'校正胜率/值':>14}{'95%CI':>16}{'n':>5}{'p':>9}")
    for key in ("R29_d vs q_48窗口", "R30_c vs t_48窗口"):
        r = res[key]
        ci = f"[{r['CI'][0]:.2f},{r['CI'][1]:.2f}]" if r["n"] else "—"
        print(f"{key:<26}{r['校正胜率']:>14.1%}{ci:>16}{r['n']:>5}{r['p']:>9.4f}")
    for tag, name in (("dq", "R34 第二判者 d vs q"), ("ct", "R34 第二判者 c vs t")):
        r = r34[tag]
        ci = f"[{r['CI'][0]:.2f},{r['CI'][1]:.2f}]" if r["n"] else "—"
        print(f"{name:<26}{r['校正胜率']:>14.1%}{ci:>16}{r['n']:>5}{r['p']:>9.4f}")
    print("\n量表（0–100，中位）：", {k: v["中位"] for k, v in rating.items()})
    print("句级 AI 判定率：", {k: f"{v['AI率']:.0%}(n={v['n']})" for k, v in sv.items()})
    print("\n问句构造（c 胜，位置校正前的分侧）：")
    for f, v in frames.items():
        print(f"  {f}: A位 {v['A位'][0]}/{v['A位'][1]}  B位 {v['B位'][0]}/{v['B位'][1]}")
    print(f"\n→ {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
