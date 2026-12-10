# -*- coding: utf-8 -*-
"""`plans/977` P0：**三位参照作者的人类七轴分布基线**（0 calls）。

为什么需要它：`code/band_twoside.py` 的「人类带」是 7 个裸点估计（`H`，n=40、无 CI），
而目标是「把 AI 文本调到人类带内」——分母没被量化过。本工具把分母变成分布。

两个口径：
  A `窗口级`（同 canon 取样口径）= `results/pool_n19/a_human_pub_3a` 的 300 篇 600–900 字窗口
      （= `plans/650`/`651` 建的三作者臂：王晋康 100 / 何夕 100 / 韩松 100）
  B `作品级`（整章/整本，不做 750 字切窗）= `作品/<作者>/**/*.txt` 的整篇原文（超过 CAP 字只取前 CAP，
      逐本一条；用于检查"切窗是否本身把轴推出带"）

读数：每轴 n / mean / median / p10 / p90 / SD / 落带率（对面 [0.7,1.4]×H）；
另有 5 个合成率：长度门、C3==0、O3c 单轴带内、**严格（单轴口径：长度∧C3∧O3c）**、
**严格（七轴口径：band_twoside.two_side）**。
不引用任何正文，只输出读数。

    python -X utf8 code/qq_human_axes.py            # 算 + 打印
    python -X utf8 code/qq_human_axes.py --json     # 只写 results/qq_human_axes.json
"""
from __future__ import annotations

import glob
import json
import os
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS          # noqa: E402
from qa_human_strict import hz     # noqa: E402

H = dict(BS.H)
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
ARM = os.path.join(ROOT, "results", "pool_n19", "a_human_pub_3a")
OUT = os.path.join(ROOT, "results", "qq_human_axes.json")
CAP = 300_000          # 作品级口径的字数上限（防 2 MB 单本把 cue_detect 拖死）
ARM_AUTHORS = ("王晋康", "何夕", "韩松")   # s1c001–100 / 101–200 / 201–300（`plans/651`）
CORPUS = {"王晋康": "王晋康", "何夕": "何夕科幻小说合集（TXT）", "韩松": "韩松"}


def read_any(path: str) -> str:
    raw = open(path, "rb").read()
    for enc in ("utf-8", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="ignore")


def pct(xs, q):
    ys = sorted(xs)
    if not ys:
        return 0.0
    k = (len(ys) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(ys) - 1)
    return ys[lo] + (ys[hi] - ys[lo]) * (k - lo)


def inb(f, x):
    return 0.7 * H[x] <= f[x] <= 1.4 * H[x]


def axis_stats(rows, x):
    v = [r[x] for r in rows]
    return {"n": len(v),
            "mean": round(st.fmean(v), 3) if v else None,
            "median": round(st.median(v), 3) if v else None,
            "p10": round(pct(v, 0.10), 3) if v else None,
            "p90": round(pct(v, 0.90), 3) if v else None,
            "sd": round(st.pstdev(v), 3) if len(v) > 1 else None,
            "in_band_pct": round(100.0 * sum(1 for r in rows if inb(r, x)) / max(len(rows), 1), 1),
            "band": [round(0.7 * H[x], 3), round(1.4 * H[x], 3)]}


def summarize(rows):
    """rows: [{O3c..ci, len, C3}, ...] → 每轴统计 + 5 个合成率。"""
    n = max(len(rows), 1)
    out = {"n": len(rows)}
    for x in AX:
        out[x] = axis_stats(rows, x)
    L = [r["len"] for r in rows]
    out["len"] = {"n": len(L), "mean": round(st.fmean(L), 1), "median": round(st.median(L), 1),
                  "p10": round(pct(L, 0.10), 1), "p90": round(pct(L, 0.90), 1),
                  "sd": round(st.pstdev(L), 1) if len(L) > 1 else None,
                  "gate_pct": round(100.0 * sum(1 for v in L if 600 <= v <= 900) / n, 1)}
    out["composite"] = {
        "len_gate_pct": round(100.0 * sum(1 for r in rows if 600 <= r["len"] <= 900) / n, 1),
        "c3_zero_pct": round(100.0 * sum(1 for r in rows if r["C3"] == 0) / n, 1),
        "o3c_band_pct": round(100.0 * sum(1 for r in rows if inb(r, "O3c")) / n, 1),
        "clean_pct": round(100.0 * sum(1 for r in rows if r["C3"] == 0 and 600 <= r["len"] <= 900) / n, 1),
        "strict_single_axis_pct": round(100.0 * sum(
            1 for r in rows if r["C3"] == 0 and 600 <= r["len"] <= 900 and inb(r, "O3c")) / n, 1),
        "seven_axes_only_pct": round(100.0 * sum(
            1 for r in rows if all(inb(r, x) for x in AX)) / n, 1),
        "strict_seven_axis_pct": round(100.0 * sum(
            1 for r in rows if r["C3"] == 0 and 600 <= r["len"] <= 900
            and all(inb(r, x) for x in AX)) / n, 1),
        "two_side_pct": round(100.0 * sum(1 for r in rows if BS.two_side(r)) / n, 1),
    }
    return out


def main() -> int:
    # ── 口径 A：三作者臂的窗口 ──────────────────────────────────────
    files = sorted(glob.glob(os.path.join(ARM, "s1c*.md")))
    if len(files) != 300:
        print("⚠ 臂内窗口数 = %d（期望 300），按 /100 推断作者", len(files))
    per_auth = {a: [] for a in ARM_AUTHORS}
    rows_all = []
    for p in files:
        tag = int(os.path.basename(p)[3:6])
        a = ARM_AUTHORS[min((tag - 1) // 100, 2)]
        f = BS.feat(open(p, encoding="utf-8-sig").read())
        per_auth[a].append(f)
        rows_all.append(f)

    # ── 口径 B：作品级（整本原文）──────────────────────────────────
    per_auth_w = {a: [] for a in ARM_AUTHORS}
    rows_w = []
    for a in ARM_AUTHORS:
        d = CORPUS[a]
        for p in sorted(glob.glob(os.path.join(ROOT, "作品", d, "**", "*.txt"), recursive=True)):
            if os.path.getsize(p) <= 20_000:
                continue
            t = read_any(p)[:CAP]
            if hz(t) < 600:
                continue
            f = BS.feat(t)
            per_auth_w[a].append(f)
            rows_w.append(f)

    res = {"schema": "qq_human_axes/1",
           "note": "人类七轴分布基线（plans/977 P0）。人锚 H 来自 code/band_twoside.py（n=40）。只存读数，不存正文。",
           "band_source": "code/band_twoside.py::H（[0.7,1.4]×H 为带）",
           "anchor_n": 40,
           "caliber_A_window": {"desc": "a_human_pub_3a 的 600–900 字窗口（同 canon 取样口径）",
                                "arm": "results/pool_n19/a_human_pub_3a",
                                "authors": {a: summarize(v) for a, v in per_auth.items()},
                                "pooled": summarize(rows_all)},
           "caliber_B_work": {"desc": "作品/<作者> 整本原文（上限 %d 字），逐本一条" % CAP,
                              "authors": {a: summarize(v) for a, v in per_auth_w.items()},
                              "pooled": summarize(rows_w)}}
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(res, ensure_ascii=False, indent=1) + "\n")

    if "--json" in sys.argv:
        print("✔ 已写", OUT)
        return 0

    for cal, key in (("口径 A｜窗口级", "caliber_A_window"), ("口径 B｜作品级", "caliber_B_work")):
        print("\n===== %s =====" % cal)
        blk = res[key]
        print("%-5s %4s %8s %8s %8s %8s %8s %7s" % ("轴", "n", "median", "mean", "p10", "p90", "SD", "落带%"))
        for x in AX:
            s = blk["pooled"][x]
            print("%-5s %4d %8.3f %8.3f %8.3f %8.3f %8s %7.1f"
                  % (x, s["n"], s["median"], s["mean"], s["p10"], s["p90"],
                     ("%.3f" % s["sd"]) if s["sd"] is not None else "-", s["in_band_pct"]))
        c = blk["pooled"]["composite"]
        print("长度门 %.1f%% ｜ C3=0 %.1f%% ｜ O3c 带内 %.1f%% ｜ 干净 %.1f%%"
              % (c["len_gate_pct"], c["c3_zero_pct"], c["o3c_band_pct"], c["clean_pct"]))
        print("**严格（单轴口径）%.1f%%** ｜ 七轴仅 %.1f%% ｜ **严格（七轴口径）%.1f%%** ｜ two_side %.1f%%"
              % (c["strict_single_axis_pct"], c["seven_axes_only_pct"],
                 c["strict_seven_axis_pct"], c["two_side_pct"]))
        print("按作者（n / 干净% / 严格单轴% / 严格七轴%）：")
        for a, s in blk["authors"].items():
            print("  %-4s %4d  %5.1f  %5.1f  %5.1f"
                  % (a, s["n"], s["composite"]["clean_pct"],
                     s["composite"]["strict_single_axis_pct"], s["composite"]["strict_seven_axis_pct"]))
    print("\n✔ 已写", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
