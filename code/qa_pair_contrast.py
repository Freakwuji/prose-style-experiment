# -*- coding: utf-8 -*-
"""两条臂的配对对比（只读，零调用）：Δ中位 + bootstrap CI + MDE，逐轴。

用法：
  python -X utf8 code/qa_pair_contrast.py --pair a_p20_s1_base:a_p20_s1_nodense
  python -X utf8 code/qa_pair_contrast.py --pair A:B --pair C:D --json qa_x

MDE 公式：2.8·√(v_A/n_A + v_B/n_B)（2026-12-06 修正，见 `plans/320` §十）。
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import statistics as st
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import qa_metrics as Q  # noqa: E402
from qa_compare import boot_ci  # noqa: E402

AXES = ["len", "C3", "O3c", "S1", "C2", "C", "Bc", "ci"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pair", action="append", required=True, help="A:B")
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    out = {}
    for spec in a.pair:
        if ":" not in spec:
            raise SystemExit("!! --pair 需要 A:B 格式：%s" % spec)
        ta, tb = spec.split(":", 1)
        A, B = Q.load(ta), Q.load(tb)
        if not A or not B:
            raise SystemExit("!! 空臂 %s=%d / %s=%d" % (ta, len(A), tb, len(B)))
        print("\n== %s − %s   (n=%d / %d)" % (ta, tb, len(A), len(B)))
        print("%-5s %9s %9s %10s %18s %8s %s" % ("轴", "A中位", "B中位", "Δ中位", "CI", "MDE", "判"))
        res = {}
        for ax in AXES:
            xa, xb = Q.col(A, ax), Q.col(B, ax)
            d = st.median(xa) - st.median(xb)
            lo, hi = boot_ci(xa, xb)
            mde = 2.8 * math.sqrt(
                st.pstdev(xa) ** 2 / len(xa) + st.pstdev(xb) ** 2 / len(xb)
            )
            excl = lo > 0 or hi < 0
            big = abs(d) >= mde
            verdict = (
                "CI排除0且超MDE"
                if excl and big
                else ("CI排除0但未超MDE" if excl else "CI含0")
            )
            res[ax] = dict(a=st.median(xa), b=st.median(xb), d=d, ci=[lo, hi], mde=mde)
            print(
                "%-5s %9.2f %9.2f %+10.2f [%+8.2f,%+8.2f] %8.2f %s"
                % (ax, st.median(xa), st.median(xb), d, lo, hi, mde, verdict)
            )
        out[spec] = res

    if a.json:
        p = pathlib.Path("results") / (a.json.replace(".json", "") + ".json")
        p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print("\n落盘：%s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
