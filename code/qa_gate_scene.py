# -*- coding: utf-8 -*-
"""`plans/422`：三档门对场景的敏感度分解。零额外调用。

用法：python -X utf8 code/qa_gate_scene.py
"""
from __future__ import annotations

import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS              # noqa: E402
from qa_compare import wilson          # noqa: E402

POOL = ROOT / "results" / "pool_n19"
PAIRS = {
    1: ("a_p12_v2", "a_q2_s1_b"),
    2: ("a_p17_s2_base", "a_q2_s2_b"),
    3: ("a_p18_s3_base", "a_q2_s3_b"),
    4: ("a_p13_s4_base", "a_q2_s4_b"),
}
LO, HI = 39.13, 78.26


def cell(tag, scene):
    rows = []
    for f in sorted((POOL / tag).glob("s%dc*.md" % scene)):
        ft = BS.feat(f.read_text(encoding="utf-8-sig"))
        ln = 600 <= ft["len"] <= 900
        c3 = ln and ft["C3"] == 0
        rows.append({"len": ln, "clean": c3,
                     "strict": c3 and (LO <= ft["O3c"] <= HI)})
    return rows


CELLS = {(s, q): cell(tag, s) for s, (a, b) in PAIRS.items() for q, tag in (("old", a), ("new", b))}
KEYS = ["len", "clean", "strict"]

# 场景级汇总（两题合并）
SC = {}
for s in PAIRS:
    rows = CELLS[(s, "old")] + CELLS[(s, "new")]
    n = len(rows)
    SC[s] = {k: sum(1 for r in rows if r[k]) / n for k in KEYS}
    SC[s]["n"] = n
    SC[s]["n_clean"] = sum(1 for r in rows if r["clean"])
    SC[s]["o3c|clean"] = (SC[s]["strict"] * n) / SC[s]["n_clean"] if SC[s]["n_clean"] else float("nan")


def sigma_scene(vals, samp_vars):
    """矩估计：Var(场景值) − mean(抽样方差)，再开方。"""
    v = st.variance(vals)
    m = st.mean(samp_vars)
    return math.sqrt(max(0.0, v - m)), math.sqrt(v), math.sqrt(m)


def main() -> int:
    print("场景   n    长度门        干净稿        严格          O3c|干净")
    for s in PAIRS:
        d = SC[s]
        w1, w2 = wilson(int(round(d["len"] * d["n"])), d["n"]), wilson(int(round(d["clean"] * d["n"])), d["n"])
        n_cl = d["n_clean"]
        w4 = wilson(int(round(d["o3c|clean"] * n_cl)), n_cl) if n_cl else (float("nan"),) * 2
        print(" s%d  %4d  %5.1f%%[%.2f,%.2f] %5.1f%%[%.2f,%.2f] %5.1f%%       %5.1f%%[%.2f,%.2f]"
              % (s, d["n"], 100 * d["len"], *w1, 100 * d["clean"], *w2, 100 * d["strict"],
                 100 * d["o3c|clean"], *w4))

    print("\n量              σ_场景(净)  σ_场景(原始)  抽样SD   说明")
    res = {}
    for k, label in (("len", "长度门"), ("clean", "干净稿"), ("strict", "严格"), ("o3c|clean", "O3c|干净")):
        vals = [SC[s][k] for s in PAIRS]
        if k == "o3c|clean":
            sv = [(SC[s][k] * (1 - SC[s][k]) / SC[s]["n_clean"]) if SC[s]["n_clean"] else 0.0 for s in PAIRS]
        else:
            sv = [SC[s][k] * (1 - SC[s][k]) / SC[s]["n"] for s in PAIRS]
        net, raw, samp = sigma_scene(vals, sv)
        res[k] = dict(net=100 * net, raw=100 * raw, samp=100 * samp)
        print("%-13s %8.2fpp  %9.2fpp  %7.2fpp" % (label, 100 * net, 100 * raw, 100 * samp))

    j1 = res["o3c|clean"]["net"] >= 10
    j2 = res["len"]["net"] < 10 and res["clean"]["net"] < 10
    j3 = res["strict"]["net"] < res["o3c|clean"]["net"]
    print("\nJ1：σ_场景(O3c|干净) = %.2fpp ≥10 ⇒ %s" % (res["o3c|clean"]["net"], "成立" if j1 else "未成立"))
    print("J2：长度门 %.2fpp、干净稿 %.2fpp 都 <10 ⇒ %s"
          % (res["len"]["net"], res["clean"]["net"], "成立" if j2 else "未成立"))
    print("J3：严格 %.2fpp < O3c|干净 %.2fpp ⇒ %s"
          % (res["strict"]["net"], res["o3c|clean"]["net"],
             "成立（门是过滤）" if j3 else "未成立（门在放大）"))

    print("\n场景排序一致性：")
    order = {k: [s for s in sorted(PAIRS, key=lambda x: -SC[x][k])] for k in KEYS + ["o3c|clean"]}
    for k in KEYS + ["o3c|clean"]:
        print("  %-9s %s" % (k, " > ".join("s%d" % s for s in order[k])))
    print("\n注：4 个场景 df=3；O3c|干净 的二项近似忽略了与长度门的相依；场景非随机样本。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
