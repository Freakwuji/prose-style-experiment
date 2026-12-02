# -*- coding: utf-8 -*-
"""R40/R42（零 API）：从原始记录重算全部读数，产出最终对照表。

不依赖 summary 字段（早期轮次没存），直接按 left_is_A/flag 从逐条记录算。
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from scipy.stats import binomtest  # noqa: E402

P50 = ROOT / "results" / "program_r50.json"
P51 = ROOT / "results" / "program_r51.json"
P52 = ROOT / "results" / "program_r52.json"
OUT = ROOT / "results" / "final_r52.json"


def load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8")).get("data", {}) if p.exists() else {}


def sides(recs: dict, flag: str = "left_is_A", pick_key: str = "pick") -> tuple[int, int, int, int]:
    aw = an = bw = bn = 0
    for k, v in recs.items():
        if k == "summary" or not isinstance(v, dict):
            continue
        p = v.get(pick_key)
        if p not in ("A", "B"):
            continue
        la = v.get(flag, True)
        won = (p == "A") if la else (p == "B")
        if la:
            an += 1; aw += won
        else:
            bn += 1; bw += won
    return aw, an, bw, bn


def wilson(k: int, n: int):
    if not n:
        return (0.0, 0.0)
    z, p = 1.96, k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def row(name: str, aw, an, bw, bn, left_label: str, right_label: str) -> dict:
    n = an + bn
    est = (((aw / an) if an else 0) + ((bw / bn) if bn else 0)) / ((bool(an) + bool(bn)) or 1)
    k = int(round(est * n))
    p_right = binomtest(n - k, n, .5, alternative="greater").pvalue if n else 1.0
    lo, hi = wilson(k, n)
    gap = abs(aw / an - bw / bn) if (an and bn) else 0.0
    return {"读数": name, "左臂": left_label, "右臂": right_label,
            "A位": [aw, an], "B位": [bw, bn], "n": n,
            "左臂胜率": est, "右臂胜率": 1 - est, "CI左臂": [lo, hi],
            "p_右臂更胜": p_right, "两侧差": gap}


def main() -> int:
    d50, d51, d52 = load(P50), load(P51), load(P52)
    rows = []

    r28 = d50.get("R28", {}).get("summary", {})
    if r28:
        rows.append({"读数": "R28 位置偏置（【A】/【B】格式）",
                     "选A比例": r28.get("a_choice", 0) / max(r28.get("n", 1), 1),
                     "n": r28.get("n", 0),
                     "分侧": f"c在A {r28.get('c_win_AB')}/{r28.get('n_AB')}；c在B {r28.get('c_win_BA')}/{r28.get('n_BA')}"})

    r29 = d50.get("R29", {})
    aw, an, bw, bn = sides({k: v for k, v in r29.items() if k != "summary"}, "d_is_A")
    rows.append(row("R29 d vs q（deepseek，48 窗口）", aw, an, bw, bn, "d", "q"))

    r30 = d51.get("R30", {})
    aw, an, bw, bn = sides({k: v for k, v in r30.items() if k != "summary"}, "left_is_A")
    rows.append(row("R30 c vs t（deepseek，旧设计）", aw, an, bw, bn, "c", "t"))

    r38 = d52.get("R38", {})
    aw, an, bw, bn = sides({k: v for k, v in r38.items() if k != "summary"}, "left_is_A")
    rows.append(row("R38 c vs t（deepseek，预注册复现）", aw, an, bw, bn, "c", "t"))

    r39 = d52.get("R39", {})
    aw, an, bw, bn = sides({k: v for k, v in r39.items() if k != "summary"}, "left_is_A")
    rows.append(row("R39 c vs t（qwen，预注册复现）", aw, an, bw, bn, "c", "t"))

    r34 = d51.get("R34", {})
    ct = {k: v for k, v in r34.items() if k != "summary" and k.startswith("ct|")}
    aw, an, bw, bn = sides(ct, "left_is_A")
    rows.append(row("R34 c vs t（qwen，旧读）", aw, an, bw, bn, "c", "t"))

    # R41：两个对照混在同一轮，用 key 前缀区分
    r41 = d52.get("R41", {})
    for tag, name, left, right in (("tvr44|", "R41 t vs r44（deepseek）", "t", "r44"),
                                   ("cvr44|", "R41 c vs r44（deepseek）", "c", "r44")):
        recs = {k: v for k, v in r41.items() if k != "summary" and k.startswith(tag)}
        aw, an, bw, bn = sides(recs, "left_is_A")
        rows.append(row(name, aw, an, bw, bn, left, right))

    r41b = d52.get("R41B", {})
    aw, an, bw, bn = sides({k: v for k, v in r41b.items() if k != "summary"}, "left_is_A")
    rows.append(row("R41B t vs r44（qwen，复核）", aw, an, bw, bn, "t", "r44"))

    print(f"{'读数':<34}{'左臂胜':>8}{'n':>5}{'p(右臂更胜)':>13}{'两侧差':>8}")
    for r in rows:
        if "左臂胜率" not in r:
            print(f"{r['读数']:<34}{'—':>8}{r['n']:>5}{'—':>13}  选A {r['选A比例']:.1%}；{r['分侧']}")
            continue
        gap = r["两侧差"]
        warn = " ⚠" if gap >= .35 else ""
        print(f"{r['读数']:<34}{r['左臂胜率']:>7.1%}{r['n']:>5}{r['p_右臂更胜']:>13.4f}{gap:>7.0%}{warn}")
        if r["A位"][1] and r["B位"][1]:
            print(f"    A位 {r['A位'][0]}/{r['A位'][1]}   B位 {r['B位'][0]}/{r['B位'][1]}"
                  f"   左臂胜率 CI [{r['CI左臂'][0]:.2f},{r['CI左臂'][1]:.2f}]")
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n→ {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
