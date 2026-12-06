# -*- coding: utf-8 -*-
"""「漂移词典」：对每个同配置重复组，在**四个终点**上检验批间差异是否超出抽样噪声（零调用）。

`plans/350` 只检验了严格率。本脚本扩展到：
  ①长度门率  ②干净稿率  ③严格率  ④`O3c` 中位
理由：若四个终点都"未超噪声"，则全项目跨批比较的可信度比原先以为的高；
若某个终点单独超噪声，那是一个**具体的**警告（例如"只有长度会漂"）。

统计：
  · 比例量：Cochran Q = Σ n_i(p_i−p̄)² / (p̄(1−p̄))，df=臂数−1；阈值 df+1.96·√(2df)
  · 中位数：按正态近似 Q = Σ((m_i−m̄)/SE_i)²，SE_i = 1.253·σ/√n_i，σ 取 `plans/315` 的 `O3c` 批内 SD 16.09

用法：python -X utf8 code/qa_drift_dict.py --min 40
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

H_O3C = 55.9
LO, HI = 0.7 * H_O3C, 1.4 * H_O3C
SIGMA_O3C = 16.09          # plans/315 的批内 SD 中位
FIELDS = ["len", "Bc", "C", "C2", "C3", "O3", "O3c", "S1", "ci"]
MEDIAN_SE_FACTOR = 1.253   # 中位数标准误 ≈ 1.253σ/√n


def endpoint_counts(rows):
    g = c = s = 0
    o3c = []
    for r in rows:
        d = dict(zip(FIELDS, r))
        o3c.append(d["O3c"])
        if 600 <= d["len"] <= 900:
            g += 1
            if d["C3"] == 0:
                c += 1
                if LO <= d["O3c"] <= HI:
                    s += 1
    o3c.sort()
    n = len(o3c)
    med = o3c[n // 2] if n % 2 else 0.5 * (o3c[n // 2 - 1] + o3c[n // 2])
    return dict(n=n, gate=g, clean=c, strict=s, o3c_med=med)


def q_prop(vals):
    """vals = [(k, n), ...] → (Q, df, 合并率%)"""
    K = sum(k for k, _ in vals)
    N = sum(n for _, n in vals)
    p = K / N
    if not (0 < p < 1):
        return 0.0, len(vals) - 1, 100 * p
    Q = sum(n * (k / n - p) ** 2 for k, n in vals) / (p * (1 - p))
    return Q, len(vals) - 1, 100 * p


def q_median(vals):
    """vals = [(med, n), ...] → (Q, df, 加权中位数均值)"""
    ws = [n / (MEDIAN_SE_FACTOR * SIGMA_O3C / math.sqrt(n)) ** 2 for _, n in vals]
    mbar = sum(w * m for w, (m, _) in zip(ws, vals)) / sum(ws)
    Q = sum((m - mbar) ** 2 / (MEDIAN_SE_FACTOR * SIGMA_O3C / math.sqrt(n)) ** 2 for m, n in vals)
    return Q, len(vals) - 1, mbar


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, default=40)
    ap.add_argument("--show", type=int, default=12)
    a = ap.parse_args()

    doc = json.loads((ROOT / "results" / "qa_arm_features.json").read_text(encoding="utf-8"))
    groups: dict[tuple, list] = {}
    dropped = []
    for tag, arm in doc["arms"].items():
        m = arm["meta"] or {}
        if len(arm["rows"]) < a.min:
            continue
        # `head` 是**未记录在 meta 里**的一个配置维度（P5 的 v1/v2 实验）。
        # 若按 (fill, skel, 场景) 分组会把它混进来——我第一版就是这么错的：
        # a_head_v2_s1 / a_p12_v1 / a_p12_v2 的 `O3c` 中位偏低，被误读成"漂移 Q=37.7"。
        if re.search(r"v1|v2", tag):
            dropped.append(tag)
            continue
        # model / temperature：实测 98 臂全部一致（deepseek-flash / 0.85），仍放进键里防御未来变化
        groups.setdefault(
            (m.get("fill"), m.get("skel"), m.get("scene_file"), m.get("model"), m.get("temperature")),
            [],
        ).append((tag, endpoint_counts(arm["rows"])))
    groups = {k: v for k, v in groups.items() if len(v) >= 2}
    if dropped:
        print("已排除 head 变体臂（meta 未记录 head，按 tag 的 v1/v2 识别）：%s\n" % "、".join(sorted(dropped)))

    print("同配置重复组的漂移词典（%d 组，每臂 n≥%d）" % (len(groups), a.min))
    print("阈值 = df+1.96·√(2df)；超阈值标 ❗\n")
    print("%-5s %-4s %-5s %5s  %-18s %-18s %-18s %-18s"
          % ("场景", "臂", "篇数", "", "长度门", "干净稿", "严格", "O3c 中位"))

    hits = {k: 0 for k in ("gate", "clean", "strict", "o3c")}
    for (fill, skel, scene, _model, _temp), mem in sorted(
            groups.items(), key=lambda kv: (str(kv[0][2]), -len(kv[1]))):
        n_tot = sum(v["n"] for _, v in mem)
        cells = []
        for key, kind in (("gate", "prop"), ("clean", "prop"), ("strict", "prop")):
            vals = [(v[key], v["n"]) for _, v in mem]
            Q, df, pooled = q_prop(vals)
            thr = df + 1.96 * math.sqrt(2 * df)
            bad = Q > thr
            hits[key] += bad
            cells.append("%5.1f%% Q=%5.1f%s" % (pooled, Q, "❗" if bad else " "))
        vals = [(v["o3c_med"], v["n"]) for _, v in mem]
        Q, df, mbar = q_median(vals)
        thr = df + 1.96 * math.sqrt(2 * df)
        bad = Q > thr
        hits["o3c"] += bad
        cells.append("%5.1f  Q=%5.1f%s" % (mbar, Q, "❗" if bad else " "))
        print("%-5s %-4d %-5d        %s" % (scene, len(mem), n_tot, "  ".join(cells)))
        # 超阈值的组逐臂列出，避免"有漂移"这种笼统说法
        if any("❗" in c for c in cells):
            order = ["gate", "clean", "strict"]
            for tag, v in sorted(mem):
                marks = []
                for key in order:
                    marks.append("%5.1f%%" % (100 * v[key] / v["n"]))
                print("      · %-24s n=%3d  门%s 干净%s 严格%s  O3c中位 %5.1f"
                      % (tag, v["n"], marks[0], marks[1], marks[2], v["o3c_med"]))

    print("\n超噪声阈值的组数：长度门 %d ／ 干净稿 %d ／ 严格 %d ／ `O3c` 中位 %d（共 %d 组）"
          % (hits["gate"], hits["clean"], hits["strict"], hits["o3c"], len(groups)))
    allbad = sum(hits.values())
    if allbad == 0:
        print("⇒ 四个终点**全部**未能证明超出抽样噪声 ⇒ 跨批比较的可信度高于原先假设。")
    else:
        print("⇒ 有终点出现超噪声差异，逐组见 ❗——必须点名是哪个终点，不能笼统说「有漂移」。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

