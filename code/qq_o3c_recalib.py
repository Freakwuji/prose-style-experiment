# -*- coding: utf-8 -*-
"""`plans/979` D2：**条件 `O3c` 分档分解 + 人锚重估**（0 calls）。

三个问题：
  ① 在「干净稿」（`C3==0 ∧ 600 ≤ len ≤ 900`）内部，人类与 AI 的 `O3c` **分档形状**是否不同；
  ② 缺口是**位置差**（整体平移）还是**形状差**（分布形状不同）——用中位差 + bootstrap CI + KS 距离判；
  ③ 人锚 `H_O3c = 55.9`（n=40、无 CI）在人类自己的分布里处于**第几百分位**；若重估，会变成多少。

输入：人类三作者臂 `results/pool_n19/a_human_pub_3a`（300）＋ `results/qa_human_strict.json`（399，独立重估）；
AI `results/qa_arm_features.json`（98 臂 9 426）。输出 `results/qq_o3c_recalib.json`。
只报读数，不碰任何冻结判据。

    python -X utf8 code/qq_o3c_recalib.py
"""
from __future__ import annotations

import glob
import json
import os
import random
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS          # noqa: E402

H_OLD = float(BS.H["O3c"])          # 55.9
BANDS = [(0, 28.0), (28.0, 39.13), (39.13, 78.26), (78.26, 110.0), (110.0, 1e9)]
LABELS = ["<28", "28–39", "39–78（旧带内）", "78–110", ">110"]
SEED = 20261205
NBOOT = 2000
OUT = os.path.join(ROOT, "results", "qq_o3c_recalib.json")


def pct(xs, q):
    ys = sorted(xs)
    if not ys:
        return 0.0
    k = (len(ys) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(ys) - 1)
    return ys[lo] + (ys[hi] - ys[lo]) * (k - lo)


def pct_rank(xs, v):
    """v 在 xs 中的百分位（<= v 的比例）。"""
    return 100.0 * sum(1 for x in xs if x <= v) / max(len(xs), 1)


def ks(a, b):
    """两样本 KS 距离（无 scipy）。"""
    xs = sorted(set(a) | set(b))
    ia = ib = 0
    A, B = sorted(a), sorted(b)
    d = 0.0
    for x in xs:
        while ia < len(A) and A[ia] <= x:
            ia += 1
        while ib < len(B) and B[ib] <= x:
            ib += 1
        d = max(d, abs(ia / len(A) - ib / len(B)))
    return d


def boot_median_diff(a, b, nboot=NBOOT, seed=SEED):
    rnd = random.Random(seed)
    ds = []
    for _ in range(nboot):
        sa = [a[rnd.randrange(len(a))] for _ in range(len(a))]
        sb = [b[rnd.randrange(len(b))] for _ in range(len(b))]
        ds.append(st.median(sb) - st.median(sa))
    return sorted(ds)


def boot_ci_median(xs, nboot=NBOOT, seed=SEED):
    rnd = random.Random(seed + 1)
    ms = []
    for _ in range(nboot):
        s = [xs[rnd.randrange(len(xs))] for _ in range(len(xs))]
        ms.append(st.median(s))
    ms.sort()
    return ms[int(0.025 * nboot)], ms[int(0.975 * nboot)]


def bucket_pct(xs):
    n = max(len(xs), 1)
    out = []
    for lo, hi in BANDS:
        out.append(round(100.0 * sum(1 for x in xs if lo <= x < hi) / n, 1))
    return out


def main() -> int:
    # ── 人类 A：三作者臂（重算 feat 拿到 C3/len）────────────────────
    rowsA = []
    for p in sorted(glob.glob(os.path.join(ROOT, "results", "pool_n19", "a_human_pub_3a", "s1c*.md"))):
        f = BS.feat(open(p, encoding="utf-8-sig").read())
        rowsA.append({"len": f["len"], "C3": f["C3"], "O3c": f["O3c"]})
    # ── 人类 B：qa_human_strict（独立样本，自带 len/C3/O3c）────────
    dB = json.load(open(os.path.join(ROOT, "results", "qa_human_strict.json"), encoding="utf-8"))
    rowsB = [{"len": r["len"], "C3": r["C3"], "O3c": r["O3c"]} for r in dB["rows"]]
    # ── AI ────────────────────────────────────────────────────────
    d = json.load(open(os.path.join(ROOT, "results", "qa_arm_features.json"), encoding="utf-8"))
    F = d["fields"]
    rowsAI = [dict(zip(F, r)) for arm in d["arms"].values() for r in arm["rows"]]

    def clean(rows):
        return [r["O3c"] for r in rows if r["C3"] == 0 and 600 <= r["len"] <= 900]

    hA, hB, ai = clean(rowsA), clean(rowsB), clean(rowsAI)
    print("干净稿（C3==0 ∧ 600–900）：人类A %d/%d ｜ 人类B %d/%d ｜ AI %d/%d\n"
          % (len(hA), len(rowsA), len(hB), len(rowsB), len(ai), len(rowsAI)))

    # ── ① 分档 ───────────────────────────────────────────────────
    print("① 分档形状（干净稿内）")
    print("%-16s %8s %8s %8s" % ("档", "人类A", "人类B", "AI"))
    for i, lab in enumerate(LABELS):
        pa, pb, pi = bucket_pct(hA)[i], bucket_pct(hB)[i], bucket_pct(ai)[i]
        print("%-16s %7.1f%% %7.1f%% %7.1f%%" % (lab, pa, pb, pi))

    # ── ② 位置差还是形状差 ────────────────────────────────────────
    print("\n② 位置 vs 形状")
    for nm, h in (("人类A", hA), ("人类B", hB)):
        print("  %s median %.2f（bootstrap 95%% CI %.2f–%.2f）p25 %.2f p75 %.2f mean %.2f"
              % ((nm, st.median(h)) + boot_ci_median(h) + (pct(h, .25), pct(h, .75), st.fmean(h))))
    print("  AI     median %.2f（bootstrap 95%% CI %.2f–%.2f）p25 %.2f p75 %.2f mean %.2f"
          % ((st.median(ai),) + boot_ci_median(ai) + (pct(ai, .25), pct(ai, .75), st.fmean(ai))))
    for nm, h in (("人类A", hA), ("人类B", hB)):
        ds = boot_median_diff(h, ai)
        print("  AI − %s 中位差 %.2f  95%% CI [%.2f, %.2f]  KS %.3f"
              % (nm, st.median(ai) - st.median(h), ds[int(.025 * NBOOT)], ds[int(.975 * NBOOT)], ks(h, ai)))
    print("  人类A vs 人类B 中位差 %.2f  KS %.3f（同族内噪声参考）"
          % (st.median(hA) - st.median(hB), ks(hA, hB)))

    # ── ③ 人锚在人类分布里的位置 + 重估 ──────────────────────────
    print("\n③ 人锚 55.9 的位置与重估")
    rel = {"H_old": H_OLD}
    for nm, h in (("人类A", hA), ("人类B", hB), ("AI", ai)):
        rel["pct_rank_of_55.9_" + nm] = round(pct_rank(h, H_OLD), 1)
        print("  55.9 在 %s 中的百分位：%5.1f%%" % (nm, pct_rank(h, H_OLD)))
    cand = {"人类A_median": round(st.median(hA), 2), "人类B_median": round(st.median(hB), 2),
            "人类A_mean": round(st.fmean(hA), 2),
            "人类A_p25": round(pct(hA, .25), 2), "人类A_p75": round(pct(hA, .75), 2)}
    rel["candidates"] = cand
    print("  候选重估：%s" % "｜".join("%s %.2f" % (k, v) for k, v in cand.items()))

    # 旧带 vs 候选带的落带率（不推荐哪个，只列后果）
    print("\n  若把带改成 [0.7,1.4]×H′ 的后果（人类A / 人类B / AI 的落带率）：")
    rows = []
    for nm, Hp in [("旧 55.9", H_OLD)] + [("H′=%s" % k, v) for k, v in cand.items()]:
        lo, hi = 0.7 * Hp, 1.4 * Hp
        ra = 100.0 * sum(1 for x in hA if lo <= x <= hi) / len(hA)
        rb = 100.0 * sum(1 for x in hB if lo <= x <= hi) / len(hB)
        ri = 100.0 * sum(1 for x in ai if lo <= x <= hi) / len(ai)
        rows.append({"anchor": nm, "H": Hp, "band": [round(lo, 2), round(hi, 2)],
                     "humanA_pct": round(ra, 1), "humanB_pct": round(rb, 1), "ai_pct": round(ri, 1)})
        print("    %-12s 带 [%6.2f,%6.2f]  人A %5.1f%%  人B %5.1f%%  AI %5.1f%%" % (nm, lo, hi, ra, rb, ri))

    res = {"schema": "qq_o3c_recalib/1",
           "note": "D2（plans/979）：条件 O3c 分档 + 人锚重估。只报读数，不改冻结判据。",
           "clean_subsets": {"humanA_n": len(hA), "humanA_total": len(rowsA),
                             "humanB_n": len(hB), "humanB_total": len(rowsB),
                             "ai_n": len(ai), "ai_total": len(rowsAI)},
           "buckets": {"labels": LABELS, "edges": BANDS,
                       "humanA_pct": bucket_pct(hA), "humanB_pct": bucket_pct(hB),
                       "ai_pct": bucket_pct(ai)},
           "position": {"humanA_median": round(st.median(hA), 2),
                        "humanA_ci": [round(x, 2) for x in boot_ci_median(hA)],
                        "humanB_median": round(st.median(hB), 2),
                        "humanB_ci": [round(x, 2) for x in boot_ci_median(hB)],
                        "ai_median": round(st.median(ai), 2),
                        "ai_ci": [round(x, 2) for x in boot_ci_median(ai)],
                        "ks_humanA_ai": round(ks(hA, ai), 3),
                        "ks_humanB_ai": round(ks(hB, ai), 3),
                        "ks_humanA_humanB": round(ks(hA, hB), 3),
                        "boot_seed": SEED, "nboot": NBOOT},
           "anchor": rel,
           "recalibration_consequences": rows}
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
    print("\n✔ 已写", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
