# -*- coding: utf-8 -*-
"""P6 的 2×2 交互读数（只读，零调用）。

2×2 = 骨架 {state, chain} × 配方 {E（八元组）, E−dense}

已有四臂（都 n=120、场景 1、同窗批次）：
  state × E        a_p20_s1_base
  state × E−dense  a_p20_s1_nodense
  chain × E        a_p19_c1_base
  chain × E−dense  a_p19_c1_nodense
另有两格同配方空转臂（a_p20_s1_null / a_p19_c1_null）用于量窗口漂移。

交互项估计量： (E_state − N_state) − (E_chain − N_chain)
MDE(交互) = 2.8 · 2·SD/√n   （n = 每格样本量；SE 是单格 SE 的 2 倍）

用法：
  python -X utf8 code/qa_p6_2x2.py
  python -X utf8 code/qa_p6_2x2.py --json qa_p6_2x2
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import random
import statistics as st
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import qa_metrics as Q  # noqa: E402

AXES = ["len", "C3", "O3c", "S1", "C2", "C", "Bc", "ci"]
REPS = 2000
SEED = 20261205

CELLS = {
    ("state", "E"): "a_p20_s1_base",
    ("state", "N"): "a_p20_s1_nodense",
    ("chain", "E"): "a_p19_c1_base",
    ("chain", "N"): "a_p19_c1_nodense",
}
DRIFT = {("state", "E"): "a_p20_s1_null", ("chain", "E"): "a_p19_c1_null"}


def inter_resample(a: list[float], b: list[float], c: list[float], d: list[float], rng):
    """(a-b)-(c-d) 的 bootstrap 分布，各格独立重抽。"""
    out = []
    for _ in range(REPS):
        sa = sorted(rng.choices(a, k=len(a)))
        sb = sorted(rng.choices(b, k=len(b)))
        sc = sorted(rng.choices(c, k=len(c)))
        sd = sorted(rng.choices(d, k=len(d)))
        out.append(
            (sa[len(sa) // 2] - sb[len(sb) // 2])
            - (sc[len(sc) // 2] - sd[len(sd) // 2])
        )
    out.sort()
    return out[int(0.025 * REPS)], out[int(0.975 * REPS) - 1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    data = {}
    for key, tag in CELLS.items():
        rows = Q.load(tag)
        if not rows:
            raise SystemExit("!! 空臂 %s (%s/%s)" % (tag, key[0], key[1]))
        data[key] = rows

    n = min(len(r) for r in data.values())
    print("== 四格（每格 n=%d，场景 1）" % n)
    for (skel, rec), rows in data.items():
        print(
            "  %-5s × %-2s  n=%3d  中位 len=%5.0f  O3c=%6.2f  S1=%6.2f  C3中位=%5.2f"
            % (
                skel,
                rec,
                len(rows),
                st.median(Q.col(rows, "len")),
                st.median(Q.col(rows, "O3c")),
                st.median(Q.col(rows, "S1")),
                st.median(Q.col(rows, "C3")),
            )
        )

    # 两格空转臂：同配方独立样本 ⇒ 窗口漂移的量级
    print("\n== 窗口漂移（同配方独立样本，state×E 与 chain×E）")
    for key, tag in DRIFT.items():
        rows = Q.load(tag)
        if not rows:
            continue
        base = data[(key[0], "E")]
        print(
            "  %-5s  E vs null：中位 len %+.1f  O3c %+.2f  S1 %+.2f"
            % (
                key[0],
                st.median(Q.col(rows, "len")) - st.median(Q.col(base, "len")),
                st.median(Q.col(rows, "O3c")) - st.median(Q.col(base, "O3c")),
                st.median(Q.col(rows, "S1")) - st.median(Q.col(base, "S1")),
            )
        )

    rng = random.Random(SEED)
    print("\n== 交互项 (E−N)|state − (E−N)|chain")
    print(
        "%-5s %8s %8s %10s %10s %8s %6s"
        % ("轴", "state内", "chain内", "交互", "CI", "MDE", "判")
    )
    res = {}
    for ax in AXES:
        xs = Q.col(data[("state", "E")], ax)
        xn = Q.col(data[("state", "N")], ax)
        ys = Q.col(data[("chain", "E")], ax)
        yn = Q.col(data[("chain", "N")], ax)
        ds = st.median(xs) - st.median(xn)
        dc = st.median(ys) - st.median(yn)
        inter = ds - dc
        lo, hi = inter_resample(xs, xn, ys, yn, rng)
        sd = st.pstdev(xs + xn + ys + yn)
        mde = 2.8 * 2.0 * sd / math.sqrt(n)
        verdict = "可判" if (lo > 0 and abs(inter) >= mde) or (hi < 0 and abs(inter) >= mde) else "不可判"
        res[ax] = dict(d_state=ds, d_chain=dc, inter=inter, ci=[lo, hi], mde=mde, n=n)
        print(
            "%-5s %+8.2f %+8.2f %+10.2f [%+7.2f,%+7.2f] %8.2f %6s"
            % (ax, ds, dc, inter, lo, hi, mde, verdict)
        )

    if a.json:
        p = pathlib.Path("results") / (a.json.replace(".json", "") + ".json")
        p.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        print("\n落盘：%s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
