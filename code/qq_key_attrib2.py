"""P127b：键级归因（稳健版）——分族单因素比较，每侧至少 4 个池。

放弃上一版的多元回归（R² 为负、共线、`c2fill` 只有 1 池）。零 LLM。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
ARR = ROOT / "results" / "qq_arrange_sweep.json"
TEN = ROOT / "results" / "qq_axis_tension.json"
OUT = ROOT / "results" / "qq_key_attrib2.json"
KEYS = ["seam2", "seam1", "nobare", "nb2", "c2fill", "nosim", "sim12", "zeroana",
        "charhook", "charhookz", "holdobj", "lema3", "long2", "short", "short2",
        "dense", "dense4", "oneclause", "subj", "subj10", "pron", "pov", "tight",
        "zeroall", "nofig", "figquota", "inword", "openfew", "base"]
MIN_N = 4


def family(tag: str) -> str:
    for pre in ("seam2_1", "r64a", "r8k", "lean6", "a_", "p76", "qm_", "p8", "p9", "c_"):
        if tag.startswith(pre):
            return pre
    return tag.split("_")[0]


def main() -> int:
    arr = json.loads(ARR.read_text(encoding="utf-8"))
    ten = {r["tag"]: r["S7"] for r in json.loads(TEN.read_text(encoding="utf-8"))["rows"]}
    pools = {k: (v["S"], ten.get(k)) for k, v in arr.items()
             if not k.startswith("_") and isinstance(v, dict) and "S" in v}
    fams: dict[str, list[str]] = {}
    for tag in pools:
        fams.setdefault(family(tag), []).append(tag)
    print("族：%s" % {k: len(v) for k, v in sorted(fams.items(), key=lambda kv: -len(kv[1]))})

    res = {}
    print("\n键 ｜ 族 ｜ 有该键的池 ｜ 无该键的池 ｜ ΔS13 ｜ ΔS7（负=压纹理）")
    for key in KEYS:
        deltas13, deltas7, npos = [], [], 0
        for fam, tags in fams.items():
            has = [t for t in tags if key in t]
            hasnot = [t for t in tags if key not in t]
            if len(has) < MIN_N or len(hasnot) < MIN_N:
                continue
            d13 = float(np.median([pools[t][0] for t in has]) -
                        np.median([pools[t][0] for t in hasnot]))
            t7 = [pools[t][1] for t in has if pools[t][1] is not None]
            o7 = [pools[t][1] for t in hasnot if pools[t][1] is not None]
            d7 = (float(np.median(t7) - np.median(o7)) if len(t7) >= MIN_N and len(o7) >= MIN_N
                  else None)
            deltas13.append(d13)
            if d7 is not None:
                deltas7.append(d7)
            npos += 1
            print("  %-10s %-8s %2d  %2d  Δ13 %+.2f  Δ7 %s"
                  % (key, fam, len(has), len(hasnot), d13,
                     "—" if d7 is None else "%+.2f" % d7))
        if npos:
            res[key] = {"families": npos, "d13": round(float(np.mean(deltas13)), 3),
                        "d7": round(float(np.mean(deltas7)), 3) if deltas7 else None}
            print("  → 平均：Δ13 %+.2f｜Δ7 %s（%d 族）"
                  % (res[key]["d13"], "—" if res[key]["d7"] is None else "%+.2f" % res[key]["d7"], npos))

    print("\n=== 同时满足「放编排(+13) + 压纹理(−7)」的键 ===")
    both = [(k, v["d13"], v["d7"]) for k, v in res.items()
            if v["d7"] is not None and v["d13"] > 0.10 and v["d7"] < -0.10]
    for k, a, b in sorted(both, key=lambda x: x[1] - x[2], reverse=True):
        print("  %-10s ΔS13 %+.2f  ΔS7 %+.2f" % (k, a, b))
    if not both:
        print("  无（在每族至少 %d 池的约束下，没有键同时做到两件事）" % MIN_N)
    res["_both"] = both
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
