"""P22 的 W2 判据工具：从正文重算 `s`（相邻句共享实字数）、`n`（句均实字数），
并验证 `O3c ≈ 1000·s/(2n−s)` 这条算术（`plans/299`）。

零调用：只读 `results/pool_n19/<tag>/*.md`。

用法：
    python -X utf8 code/qa_share.py --tag a_p22_s1_base --tag a_p22_s1_ch2 --docs 25
"""

from __future__ import annotations

import argparse
import glob
import os
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cohesion as CO  # noqa: E402
import qa_metrics as Q  # noqa: E402


def doc_share(text: str) -> tuple[float, float, float] | None:
    """-> (s, n, O3c_公式) ；句数不足返回 None。切片与取实字都用 cohesion 自己的函数。"""
    ss = CO.split_sents(text)
    sets = [set(CO.content(x)) for x in ss]
    sets = [c for c in sets if c]
    if len(sets) < 4:
        return None
    pairs = list(zip(sets, sets[1:]))
    s = st.mean(len(a & b) for a, b in pairs)
    n = st.mean(len(c) for c in sets)
    if s <= 0:
        return None
    return s, n, 1000.0 * s / (2 * n - s)


def arm_share(tag: str, docs: int) -> dict:
    root = Q.Q.ROOT if hasattr(Q, "Q") else "."
    for base in ("results/pool_n19/%s" % tag, os.path.join(root, "results/pool_n19/%s" % tag)):
        fs = sorted(glob.glob(os.path.join(base, "s*c*.md")))
        if fs:
            break
    else:
        raise SystemExit("!! 找不到 %s 的正文" % tag)
    if docs:
        fs = fs[:docs]
    rows = [r for r in (doc_share(open(f, encoding="utf-8").read()) for f in fs) if r]
    if not rows:
        raise SystemExit("!! %s 无可用文档" % tag)
    s = st.mean(r[0] for r in rows)
    n = st.mean(r[1] for r in rows)
    pred = st.mean(r[2] for r in rows)
    m = Q.load(tag)
    meas = st.mean(x["O3c"] for x in m) if m else float("nan")
    return {"tag": tag, "docs": len(rows), "s": s, "n": n, "pred": pred, "meas": meas}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", action="append", required=True)
    ap.add_argument("--docs", type=int, default=25, help="每臂最多读几篇（0=全部）")
    a = ap.parse_args()
    print("%-22s %4s %6s %6s %8s %8s %7s" % ("tag", "篇", "s", "n", "公式O3c", "实测O3c", "误差"))
    out = []
    for t in a.tag:
        r = arm_share(t, a.docs)
        out.append(r)
        print(
            "%-22s %4d %6.2f %6.1f %8.1f %8.1f %+7.1f"
            % (r["tag"], r["docs"], r["s"], r["n"], r["pred"], r["meas"], r["meas"] - r["pred"])
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
