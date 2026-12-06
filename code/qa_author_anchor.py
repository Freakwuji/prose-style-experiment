# -*- coding: utf-8 -*-
"""人类锚 H 是不是三位作者的混合物？（`plans/368` 预注册的执行脚本，零调用）

窗口：每部作品取 5 个中段窗口（起点 15/30/45/60/75%），避开开头（`plans/367` 已证开头抬高句长）。
轴：直接调用 band_twoside.feat（与全线下游口径一致）七轴 O3c/O3/S1/C2/C/Bc/ci。

判据（写死在 `plans/368` §三）：
  每轴 spread=max(作者均值)-min(作者均值)；mean_hw=三作者 1.96*SD/sqrt(n) 的均值；
  spread>2*mean_hw ⇒ 该轴「作者依赖」。主判据：≥4 轴作者依赖 ⇒ 人类锚是混合物、'像人'未定义。

用法：python -X utf8 code/qa_author_anchor.py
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

import cohesion as K      # noqa: E402
import band_twoside as BS  # noqa: E402
import h_band_lead as HB   # noqa: E402

AXES = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
FRACS = [0.15, 0.30, 0.45, 0.60, 0.75]
WIN = 800
MAX_WORKS = 8
SENT_END = "。！？…"


def windows(t: str) -> list[str]:
    L = len(t)
    out = []
    for f in FRACS:
        i = int(L * f)
        seg = t[i:i + int(WIN * 1.35)]
        cut = -1
        for j, ch in enumerate(seg):
            if ch in SENT_END:
                cut = j
            if len(K.hz(seg[:j])) >= WIN:
                break
        if cut < 0:
            continue
        seg = seg[:cut + 1]
        if len(K.hz(seg)) >= 400:
            out.append(seg)
    return out


def author_stats(name, mode, d):
    works = HB.load_files(d) if mode == "files" else HB.load_sections(d)
    rows = []
    for stem, t in works[:MAX_WORKS]:
        for w in windows(t):
            try:
                rows.append(BS.feat(w))
            except Exception:
                continue
    if len(rows) < 10:
        return None
    out = {"n_windows": len(rows), "n_works": min(len(works), MAX_WORKS)}
    for a in AXES:
        xs = [r[a] for r in rows]
        sd = st.stdev(xs) if len(xs) > 1 else 0.0
        out[a] = dict(mean=st.mean(xs), sd=sd,
                      hw=1.96 * sd / math.sqrt(len(xs)), n=len(xs))
    return out


def main() -> int:
    stats = {}
    print("=== 按作者重算七轴（中段窗口，每作者 ≤8 部 × 5 窗口）===")
    for nm, (mode, d) in HB.PEERS.items():
        s = author_stats(nm, mode, d)
        if s:
            stats[nm] = s
            print("%-6s 窗口 %d 个（%d 部作品）" % (nm, s["n_windows"], s["n_works"]))
    if len(stats) < 2:
        print("作者不足，退出。")
        return 0

    print("\n%-5s %-34s %8s %8s %8s %6s %s"
          % ("轴", "各作者均值 [95%CI]", "极差", "mean_hw", "阈值", "H", "判定"))
    flagged = []
    for a in AXES:
        means = {nm: s[a]["mean"] for nm, s in stats.items()}
        ci = {nm: (s[a]["mean"] - s[a]["hw"], s[a]["mean"] + s[a]["hw"]) for nm, s in stats.items()}
        spread = max(means.values()) - min(means.values())
        mhw = st.mean(s[a]["hw"] for s in stats.values())
        thr = 2 * mhw
        dep = spread > thr
        if dep:
            flagged.append(a)
        s_ci = " ".join("%s=%.1f[%.1f,%.1f]" % (nm, means[nm], ci[nm][0], ci[nm][1]) for nm in stats)
        print("%-5s %-34s %8.2f %8.2f %8.2f %6.2f %s"
              % (a, s_ci[:34], spread, mhw, thr, BS.H.get(a, float("nan")),
                 "**作者依赖**" if dep else "同质"))

    print("\n--- 主判据（`plans/368` §三）---")
    print("作者依赖的轴：%s（%d / 7）" % ("、".join(flagged) if flagged else "无", len(flagged)))
    if len(flagged) >= 4:
        print("判决：**人类锚 H 是混合物 ⇒「像人」未定义**，须按作者分别指定目标。")
    else:
        print("判决：**锚点基本同质**，H 可继续当单一目标。")

    print("\n--- 副：H 是否落在作者均值区间内 ---")
    for a in AXES:
        lo = min(s[a]["mean"] for s in stats.values())
        hi = max(s[a]["mean"] for s in stats.values())
        h = BS.H.get(a)
        if h is None:
            continue
        print("  %-4s H=%-7.2f 作者区间 [%.2f, %.2f]  %s"
              % (a, h, lo, hi, "✅ 在区间内" if lo <= h <= hi else "❌ 在区间外"))

    p = ROOT / "results" / "qa_author_anchor.json"
    p.write_text(json.dumps({"axes": AXES, "per_author": stats, "flagged": flagged,
                             "verdict": "mixture" if len(flagged) >= 4 else "homogeneous"},
                            ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % p.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
