# -*- coding: utf-8 -*-
"""P8 补全 2×4（N 阶梯 × 冲突），判别「不数数」还是「冲突」（`plans/377` 执行脚本，零调用）

主结果：逐篇比喻条数 `D.detect(t)["n"]["C"]`。
判据见 `plans/377` §三（J1/J2/J3 已写死）。

用法：python -X utf8 code/qa_p8_2x4.py
"""
from __future__ import annotations

import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import defect_axes as D  # noqa: E402
import cohesion as K     # noqa: E402

E = "dense,charhook,nobare,nb2,holdobj,zeroana,lema3,seam2"
POOL = ROOT / "results" / "pool_n19"

CELLS = {
    (0, "low"): ["a_p8_n0_low"],
    (1, "low"): ["a_p8_n1_low"],
    (2, "low"): ["a_p8_n2_low"],
    (None, "low"): ["a_p8_ninf_low"],
    (0, "high"): ["a_p6_state_nofig"],
    (1, "high"): ["a_p8_n1_high"],
    (2, "high"): ["a_p8_n2_high"],
    (None, "high"): None,  # E 配方 · state · 场景1 的全部臂
}


def docs_of(tags):
    out = []
    for tag in tags:
        d = POOL / tag
        for f in sorted(d.glob("s1c*.md")):
            if ".skel" in f.name or ".meta" in f.name:
                continue
            out.append(f.read_text(encoding="utf-8-sig"))
    return out


def e_state_docs():
    j = json.loads((ROOT / "results" / "qa_arm_features.json").read_text(encoding="utf-8"))
    tags = [t for t, v in j["arms"].items()
            if v["meta"].get("scene_file") == 1 and v["meta"].get("fill") == E
            and v["meta"].get("skel") == "state" and len(v["rows"]) >= 60]
    return docs_of(tags), tags


def med_se(xs):
    return 1.253 * st.stdev(xs) / (len(xs) ** 0.5)


def main() -> int:
    R = {}
    for k, tags in CELLS.items():
        if tags is None:
            texts, tg = e_state_docs()
        else:
            texts, tg = docs_of(tags), tags
        cnt = [D.detect(t)["n"]["C"] for t in texts]
        R[k] = dict(n=len(cnt), cnt=cnt, tags=tg)
        print("  N=%-4s %-4s n=%-5d 均=%6.3f 中位=%5.1f 句数均=%5.1f 篇幅均=%6.0f"
              % (str(k[0] if k[0] is not None else "∞"), k[1], len(cnt),
                 st.mean(cnt), st.median(cnt),
                 st.mean([len(K.split_sents(t)) for t in texts]),
                 st.mean([len(D.hz(t)) for t in texts])))

    print("\n=== 达标率（条数 ≤ N）===")
    for N in (0, 1, 2):
        for c in ("low", "high"):
            xs = R[(N, c)]["cnt"]
            p = 100.0 * sum(1 for x in xs if x <= N) / len(xs)
            print("  N=%d %-4s 达标 %6.1f%%  (n=%d)" % (N, c, p, len(xs)))

    def se(k):
        return med_se(R[k]["cnt"])

    def m(k):
        return st.median(R[k]["cnt"])

    print("\n=== J1：每个冲突水平内 N=0 vs N=∞ ===")
    for c in ("low", "high"):
        d = m((0, c)) - m((None, c))
        s = math.sqrt(se((0, c)) ** 2 + se((None, c)) ** 2)
        mde = 2.8 * s
        print("  %-4s Δ=%+7.3f  SE %.3f  MDE %.3f  z=%.2f  ⇒ %s"
              % (c, d, s, mde, abs(d) / mde if mde else 0,
                 "计数已执行（排除完全不数数）" if abs(d) > mde else "未能证明"))

    print("\n=== J2：ΔΔ（主判据）===")
    dd = (m((0, "low")) - m((None, "low"))) - (m((0, "high")) - m((None, "high")))
    sdd = math.sqrt(sum(se(k) ** 2 for k in ((0, "low"), (None, "low"), (0, "high"), (None, "high"))))
    mde = 2.8 * sdd
    z = abs(dd) / mde if mde else 0
    if abs(dd) > mde and abs(dd) > 1.96 * sdd and dd < 0:
        verd = "冲突"
    elif abs(dd) > mde and abs(dd) > 1.96 * sdd:
        verd = "冲突（方向与预言相反）"
    elif abs(dd) <= 1.96 * sdd:
        verd = "未能证明"
    else:
        verd = "未能证明"
    print("  ΔΔ=%+7.3f  SE %.3f  MDE %.3f  z=%.2f  ⇒ %s" % (dd, sdd, mde, z, verd))

    print("\n=== J3：N=1 达标率交叉验证 ===")
    print("  低冲突 %.1f%% vs 362 的 58%%" % (100.0 * sum(1 for x in R[(1, "low")]["cnt"] if x <= 1) / len(R[(1, "low")]["cnt"])))

    out = ROOT / "results" / "qa_p8_2x4.json"
    out.write_text(json.dumps({"cells": {"%s|%s" % (("inf" if k[0] is None else k[0]), k[1]):
                                         dict(n=v["n"], mean=st.mean(v["cnt"]), median=st.median(v["cnt"]),
                                              tags=v["tags"]) for k, v in R.items()},
                               "j1": {c: m((0, c)) - m((None, c)) for c in ("low", "high")},
                               "j2_dd": dd, "j2_se": sdd, "j2_mde": mde, "verdict": verd},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 results/qa_p8_2x4.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
