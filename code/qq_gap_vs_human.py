# -*- coding: utf-8 -*-
"""`plans/977` P1：**AI vs 人类的逐轴分布对照**（0 calls）。

输入：`results/qq_human_axes.json`（P0，人类三作者窗口级）＋ `results/qa_arm_features.json`（98 臂 9 426 篇）。
输出：`results/qq_gap_vs_human.json` + 一张 7 行对照表。

核心判定：
  ① 每轴：人类 median/p10/p90 vs AI median/p10/p90，差值与 p10–p90 重叠率；
  ② **带宽判定**：`[0.7,1.4]×H` 是否比人类自身的 p10–p90 还窄（若是，"落带率"测的是紧不紧，不是像不像人）；
  ③ 五个合成率的人类/AI 并排（长度门 / C3=0 / 干净 / O3c 单轴 / 严格单轴 / 七轴 / 严格七轴）。
"""
from __future__ import annotations

import json
import os
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS          # noqa: E402

H = dict(BS.H)
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
OUT = os.path.join(ROOT, "results", "qq_gap_vs_human.json")


def pct(xs, q):
    ys = sorted(xs)
    if not ys:
        return 0.0
    k = (len(ys) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(ys) - 1)
    return ys[lo] + (ys[hi] - ys[lo]) * (k - lo)


def overlap(a1, a2, b1, b2):
    """两个区间的重叠占各自并集的长度比。"""
    lo, hi = max(a1, b1), min(a2, b2)
    if hi <= lo:
        return 0.0
    return (hi - lo) / (max(a2, b2) - min(a1, b1))


def inb(f, x):
    return 0.7 * H[x] <= f[x] <= 1.4 * H[x]


def main() -> int:
    hum = json.load(open(os.path.join(ROOT, "results", "qq_human_axes.json"), encoding="utf-8"))
    hp = hum["caliber_A_window"]["pooled"]
    d = json.load(open(os.path.join(ROOT, "results", "qa_arm_features.json"), encoding="utf-8"))
    F = d["fields"]
    ai = [r if isinstance(r, dict) else dict(zip(F, r))
          for arm in d["arms"].values() for r in arm["rows"]]
    n = len(ai)

    rows = []
    print("%-5s %26s %26s %8s %8s %7s %7s" % ("轴", "人类 median[p10,p90]", "AI median[p10,p90]",
                                              "差(中位)", "重叠", "人落带", "AI落带"))
    for x in AX:
        a_med = st.median([r[x] for r in ai])
        a10, a90 = pct([r[x] for r in ai], 0.10), pct([r[x] for r in ai], 0.90)
        h = hp[x]
        ov = overlap(h["p10"], h["p90"], a10, a90)
        ai_in = 100.0 * sum(1 for r in ai if inb(r, x)) / n
        rows.append({"axis": x, "band": [round(0.7 * H[x], 3), round(1.4 * H[x], 3)],
                     "human": {"median": h["median"], "p10": h["p10"], "p90": h["p90"],
                               "in_band_pct": h["in_band_pct"]},
                     "ai": {"median": round(a_med, 3), "p10": round(a10, 3), "p90": round(a90, 3),
                            "in_band_pct": round(ai_in, 1)},
                     "median_diff_ai_minus_human": round(a_med - h["median"], 3),
                     "p10p90_overlap": round(ov, 3),
                     # 带是否比人类自然分散窄：人类 p10/p90 有一侧越出带即"带更窄"
                     "band_narrower_than_human_p10p90": bool(h["p10"] < 0.7 * H[x] or h["p90"] > 1.4 * H[x])})
        print("%-5s %10.3f[%8.3f,%8.3f] %10.3f[%8.3f,%8.3f] %8.3f %7.2f %6.1f%% %6.1f%%"
              % (x, h["median"], h["p10"], h["p90"], a_med, a10, a90,
                 a_med - h["median"], ov, h["in_band_pct"], ai_in))

    def comp(rows_, lenkey="len"):
        m = max(len(rows_), 1)
        return {
            "len_gate_pct": round(100.0 * sum(1 for r in rows_ if 600 <= r[lenkey] <= 900) / m, 1),
            "c3_zero_pct": round(100.0 * sum(1 for r in rows_ if r["C3"] == 0) / m, 1),
            "clean_pct": round(100.0 * sum(1 for r in rows_
                                           if r["C3"] == 0 and 600 <= r[lenkey] <= 900) / m, 1),
            "o3c_band_pct": round(100.0 * sum(1 for r in rows_ if inb(r, "O3c")) / m, 1),
            "strict_single_axis_pct": round(100.0 * sum(
                1 for r in rows_ if r["C3"] == 0 and 600 <= r[lenkey] <= 900 and inb(r, "O3c")) / m, 1),
            "seven_axes_only_pct": round(100.0 * sum(
                1 for r in rows_ if all(inb(r, x) for x in AX)) / m, 1),
            "strict_seven_axis_pct": round(100.0 * sum(
                1 for r in rows_ if r["C3"] == 0 and 600 <= r[lenkey] <= 900
                and all(inb(r, x) for x in AX)) / m, 1),
        }

    ai_c = comp(ai)
    # 人类侧直接复用 P0 的合成率（同一套定义）
    hu_c = hum["caliber_A_window"]["pooled"]["composite"]
    hu_c = {k: hu_c[k] for k in ai_c}

    print("\n%-22s %10s %10s %10s" % ("合成率", "人类(n=300)", "AI(n=%d)" % n, "差(AI−人)"))
    for k in ai_c:
        print("%-22s %9.1f%% %9.1f%% %+9.1f" % (k, hu_c[k], ai_c[k], ai_c[k] - hu_c[k]))

    narrow = [r["axis"] for r in rows if r["band_narrower_than_human_p10p90"]]
    res = {"schema": "qq_gap_vs_human/1",
           "note": "AI vs 人类三作者窗口级分布对照（plans/977 P1）。只存读数。",
           "ai_source": "results/qa_arm_features.json（98 臂 %d 篇，含早期失败臂）" % n,
           "human_source": "results/qq_human_axes.json::caliber_A_window::pooled（300 篇）",
           "axes": rows,
           "composite_human": hu_c, "composite_ai": ai_c,
           "band_narrower_than_human_on": narrow,
           "verdict": {
               "c2_band_narrower": ("C2" in narrow),
               "human_seven_axis_pct": hu_c["strict_seven_axis_pct"],
               "ai_seven_axis_pct": ai_c["strict_seven_axis_pct"],
               "note": "若人类自身七轴口径也≈0，则七轴联合集不是『人类带』"}}
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
    print("\n带宽比人类自然分散还窄的轴：%s" % ("、".join(narrow) or "无"))
    print("✔ 已写", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
