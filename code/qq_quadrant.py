"""P126：四象限检验（预注册并入本轮 plans/426）——是否存在"编排放宽 + 纹理收紧"的配置。

以 `s1_lean6_200` 为参照（主力族代表），对 83 个两轴齐备的池算
Δ13 = S13 − S13_ref（正=编排放宽，方向正确）、Δ7 = S7 − S7_ref（负=纹理收紧，方向正确）。
零 LLM。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
TEN = ROOT / "results" / "qq_axis_tension.json"
ARR = ROOT / "results" / "qq_arrange_sweep.json"
OUT = ROOT / "results" / "qq_quadrant.json"
REF = "s1_lean6_200"
NOISE = 0.30          # 排列轴池内极差 0.294；纹理轴取同量级
BAND13 = 4.824
BAND7 = 4.038


def main() -> int:
    t = json.loads(TEN.read_text(encoding="utf-8"))
    arr = json.loads(ARR.read_text(encoding="utf-8"))
    rows = {r["tag"]: (r["S13"], r["S7"]) for r in t["rows"]}
    if REF not in rows:
        # 参照不在两轴交集里：用最接近的可用池
        cand = [k for k in rows if "lean6_200" in k]
        ref = cand[0] if cand else sorted(rows)[0]
        print("⚠️ 参照 %s 不在交集，改用 %s" % (REF, ref))
    else:
        ref = REF
    a0, b0 = rows[ref]
    print("参照 %s：排列 S %.3f｜纹理 S %.3f（噪声阈 ±%.2f）" % (ref, a0, b0, NOISE))
    print("人类带：排列 4.589–4.824｜纹理 ≤ 4.038\n")

    quad = {"desired(+13,-7)": [], "widen_both": [], "narrow_both": [], "(-13,+7)": [],
            "flat": []}
    for tag, (a, b) in sorted(rows.items()):
        if tag == ref:
            continue
        d13, d7 = a - a0, b - b0
        if abs(d13) <= NOISE and abs(d7) <= NOISE:
            quad["flat"].append((tag, d13, d7)); continue
        if d13 > NOISE and d7 < -NOISE:
            quad["desired(+13,-7)"].append((tag, d13, d7))
        elif d13 > NOISE and d7 > NOISE:
            quad["widen_both"].append((tag, d13, d7))
        elif d13 < -NOISE and d7 < -NOISE:
            quad["narrow_both"].append((tag, d13, d7))
        else:
            quad["(-13,+7)"].append((tag, d13, d7))

    for k, v in quad.items():
        print("%-16s %d 池 %s" % (k, len(v), [x[0] for x in v[:6]]))
    des = sorted(quad["desired(+13,-7)"], key=lambda x: x[2])
    if des:
        print("\n方向正确的池（按纹理降幅排序）：")
        for tag, d13, d7 in des:
            a, b = rows[tag]
            print("  %-22s 排列 %.3f(%+.2f)｜纹理 %.3f(%+.2f)%s%s"
                  % (tag, a, d13, b, d7,
                     " 排列✅" if a <= BAND13 else "", " 纹理✅" if b <= BAND7 else ""))
    out = {"ref": ref, "ref_S13": a0, "ref_S7": b0, "noise": NOISE,
           "counts": {k: len(v) for k, v in quad.items()},
           "desired": [{"tag": g, "S13": rows[g][0], "S7": rows[g][1],
                        "d13": round(x, 3), "d7": round(y, 3)} for g, x, y in des]}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
