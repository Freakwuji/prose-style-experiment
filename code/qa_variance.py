# -*- coding: utf-8 -*-
"""场景（材料）× 配方的方差分解（只读，零调用）。

问题：`O3c` 的变异，主要来自**换材料（场景）**还是**改配方**？
这决定后续投入方向，也决定"配方结论能不能跨场景引用"。

做法（不做模型拟合，只报可比的两组离散度）：
  · 固定配方、变场景：同一 `fill`+`skel` 在不同场景的臂 → 组均值的 SD
  · 固定场景、变配方：同一场景下不同 `fill` 的臂 → 组均值的 SD

用**均值**（方差分解需要可加量），并按 n 校正抽样误差：
  SD_真 = √(max(0, SD_观测² − SE_均值²))
"""
from __future__ import annotations

import json
import pathlib
import statistics as st
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS

BASE = ROOT / "results" / "pool_n19"


def arm(tag):
    d = BASE / tag
    fs = []
    for f in sorted(d.glob("s*c*.md")):
        if ".skel" in f.name or ".meta" in f.name:
            continue
        fs.append(BS.feat(f.read_text(encoding="utf-8-sig")))
    if not fs:
        return None
    return fs


def moment(tag, axis="O3c"):
    fs = arm(tag)
    if fs is None:
        return None
    xs = [f[axis] for f in fs]
    m = st.mean(xs)
    sd = st.pstdev(xs)
    return dict(tag=tag, n=len(xs), mean=m, sd=sd, se=sd / len(xs) ** 0.5)


def spread(rows, label):
    ms = [r["mean"] for r in rows]
    ses = [r["se"] for r in rows]
    obs = st.pstdev(ms) if len(ms) > 1 else 0.0
    # 平均抽样误差作为噪声水平
    noise = st.mean(ses) if ses else 0.0
    true_sd = (max(0.0, obs ** 2 - noise ** 2)) ** 0.5
    print("  %-28s k=%d  组均值 %s" % (label, len(ms), " ".join("%.1f" % m for m in ms)))
    print("  %-28s 观测 SD=%.2f  抽样误差≈%.2f  ⇒ 真 SD≈%.2f"
          % ("", obs, noise, true_sd))
    return true_sd


def main():
    axis = sys.argv[1] if len(sys.argv) > 1 else "O3c"
    print("轴 = %s\n" % axis)

    # 固定配方 E（state, 8 键），跨 4 个场景
    e8 = ["a_p20_s1_base", "a_p17_s2_base", "a_p18_s3_base", "a_p28_s4_base"]
    print("[A] 固定配方 E（state·8键）· 变场景")
    rows = [moment(t, axis) for t in e8]
    rows = [r for r in rows if r]
    sd_scene = spread(rows, "场景间")

    print("\n[B] 固定场景 1（state）· 变配方")
    s1 = [("E 8键", "a_p20_s1_base"), ("E−dense", "a_p20_s1_nodense"),
          ("E+dense4", "a_p25_s1_d4")]
    rows = []
    for lbl, t in s1:
        r = moment(t, axis)
        if r:
            r["tag"] = lbl
            rows.append(r)
    sd_rec1 = spread(rows, "配方间·场景1")

    print("\n[C] 固定场景 4（state）· 变配方")
    s4 = [("E 8键", "a_p28_s4_base"), ("E−dense", "a_p33b_s4_nodense"),
          ("E+dense4", "a_p24_s4_d4")]
    rows = []
    for lbl, t in s4:
        r = moment(t, axis)
        if r:
            r["tag"] = lbl
            rows.append(r)
    sd_rec4 = spread(rows, "配方间·场景4")

    print("\n===== 结论（%s）=====" % axis)
    print("  场景间真 SD     ：%.2f" % sd_scene)
    print("  配方间真 SD（场景1）：%.2f" % sd_rec1)
    print("  配方间真 SD（场景4）：%.2f" % sd_rec4)
    r = st.mean([sd_rec1, sd_rec4])
    print("  比值（场景/配方）    ：%.2f 倍" % (sd_scene / r if r else float("inf")))


if __name__ == "__main__":
    main()
