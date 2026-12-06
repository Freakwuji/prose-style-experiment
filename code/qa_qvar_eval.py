# -*- coding: utf-8 -*-
"""`plans/444`：场景 4 三道题的读数对比（零额外调用）。

三道题：原题（n13，`a_p13_s4_base` n=120）、第二题（`408` 手写，`a_q2_s4_b` n=40）、
第三题（本批手写，`a_q3_s4_c` n=120）。

用法：python -X utf8 code/qa_qvar_eval.py
"""
from __future__ import annotations

import hashlib
import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS     # noqa: E402
import gen_pool_n19 as G      # noqa: E402
import qa_compare as Q        # noqa: E402

ARMS = [("原题 n13", "a_p13_s4_base", None),
        ("第二题 408", "a_q2_s4_b", None),
        ("第三题 本批", "a_q3_s4_c", "plans/444-题面-s4-第三题.txt")]
SEED = 20261205


def question_md5(tag, path):
    if path:
        t = (ROOT / path).read_text(encoding="utf-8").strip()
        return hashlib.md5(t.encode()).hexdigest()[:10]
    # 只有**确实已知**题面文本的臂才给 md5；其余写「未知」——不许拿 n13 的 md5 冒充（第 30 条）
    if tag == "a_p13_s4_base":
        return hashlib.md5(G.brief(4).encode()).hexdigest()[:10]
    return "未知"


def rates(tag, scene=4):
    d = ROOT / "results" / "pool_n19" / tag
    rows = []
    for f in sorted(d.glob("s%dc*.md" % scene)):
        ft = BS.feat(f.read_text(encoding="utf-8-sig"))
        ln = ft["len"]
        rows.append({"len": ln, "C3": ft["C3"], "O3c": ft["O3c"],
                     "gate": 600 <= ln <= 900,
                     "clean": 600 <= ln <= 900 and ft["C3"] == 0,
                     "strict": 600 <= ln <= 900 and ft["C3"] == 0 and 39.13 <= ft["O3c"] <= 78.26})
    n = len(rows)
    out = {"n": n, "med_len": st.median([r["len"] for r in rows]),
           "O3c_med": st.median([r["O3c"] for r in rows])}
    for k in ("gate", "clean", "strict"):
        k_ = sum(1 for r in rows if r[k])
        out[k] = k_ / n
        out[k + "_ci"] = Q.wilson(k_, n)
        out[k + "_mde"] = 2.8 * math.sqrt(out[k] * (1 - out[k]) / n)
        out[k + "_k"] = k_
    out["len_sd"] = st.pstdev([r["len"] for r in rows])
    out["med_mde"] = 2.8 * 1.253 * out["len_sd"] / math.sqrt(n)
    return out


def main() -> int:
    res = {}
    print("%-14s %5s %6s %10s %16s %14s %16s %8s" %
          ("题", "n", "md5", "长度门", "严格率[95%CI]", "O3c 中位", "中位长度", "干净稿"))
    for name, tag, path in ARMS:
        r = rates(tag)
        r["md5"] = question_md5(tag, path)
        res[name] = r
        lo, hi = r["strict_ci"]
        print("%-14s %5d %6s %6.1f%% %8.1f%%[%.0f,%.0f] %10.1f %8.1f %8.1f%%"
              % (name, r["n"], r["md5"], 100 * r["gate"], 100 * r["strict"],
                 100 * lo, 100 * hi, r["O3c_med"], r["med_len"], 100 * r["clean"]))

    ss = [res[k]["strict"] for k, _, _ in ARMS]
    rng = 100 * (max(ss) - min(ss))
    # 纯噪声下三题极差的期望：单题 SE 用 √(p(1-p)/n)，取三题平均 SE
    se_each = [res[k]["strict_mde"] / 2.8 for k, _, _ in ARMS]
    se_avg = st.mean(se_each)
    print("\n严格率极差 = **%.1fpp**（三题 %s）" %
          (rng, " / ".join("%.1f%%" % (100 * s) for s in ss)))
    print("单题 SE 均值 %.1fpp ⇒ 纯噪声下极差期望约 %.1fpp" % (100 * se_avg, 100 * 2.9 * se_avg))
    pooled = sum(res[k]["strict_k"] for k, _, _ in ARMS) / sum(res[k]["n"] for k, _, _ in ARMS)
    print("三题合并严格率 = %.1f%%（n=%d）" % (100 * pooled, sum(res[k]["n"] for k, _, _ in ARMS)))
    sd3 = st.pstdev(ss)
    se3 = sd3 / math.sqrt(3) if len(ss) == 3 else float("nan")
    print("三题 SD = %.1fpp ⇒ 三题均值的 SE = %.1fpp（443 预测 2.84pp 是按 σ_题面/√3 加权口径）"
          % (100 * sd3, 100 * se3))
    d13 = abs(res["原题 n13"]["strict"] - pooled)
    print("原题 vs 三题合并：Δ = %.1fpp（J3 门槛 19.45pp）" % (100 * d13))

    print("\n—— 判据 ——")
    print("J1（极差 ≥ 10pp）：%.1fpp ⇒ %s" % (rng, "成立" if rng >= 10 else
                                          ("**未能证明题面效应**" if rng < 9 else "临界")))
    print("J2（三题均值 SE 落在 2.84pp ± MDE 内）：%.1fpp vs 预测 2.84pp"
          "（MDE 取 %.1fpp）⇒ %s"
          % (100 * se3, 100 * (2.8 * se3), "成立" if abs(se3 - 0.0284) <= 2.8 * se3 else "**未成立**"))
    print("J3（|原题 − 三题合并| ≤ 19.45pp）：%.1fpp ⇒ %s"
          % (100 * d13, "成立" if d13 <= 0.1945 else "**未成立**"))

    (ROOT / "results" / "qa_qvar_eval.json").write_text(
        json.dumps({"arms": res, "range_pp": rng, "pooled_strict": pooled,
                    "sd3": sd3, "se3": se3, "d13": d13}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print("\n→ results/qa_qvar_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
