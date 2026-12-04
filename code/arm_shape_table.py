# -*- coding: utf-8 -*-
"""把各臂放到**含离散度指标**的新坐标系里，重排"离人类多远"。

背景（R344 途中）：原 6 个可靠指标全是"位置类"（句长均值、分句密度、标点密度…），
没有一个测**离散度**。`plans/202` 扩筛后：
  sent_sd        R=.819  判别力 .947  人 16.67 vs 机 9.89
  long40_share   R=.873  判别力 .937  人 .175  vs 机 .038
  short15_share  R=.772  判别力 .790  人 .317  vs 机 .457
三者都是"可用"，且 sent_sd 的信度高于 sent_p90（.846）。

而 `q` 臂 sent_sd 只有 6.38 —— 位置再好，形状也不像人。

用法：
  python -X utf8 code/arm_shape_table.py            # 全部臂
  python -X utf8 code/arm_shape_table.py gen_v9/q   # 单臂
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import metric_screen as M                         # noqa: E402

R = ROOT / "results"
SHAPE = ["sent_sd", "long40_share", "short15_share"]
LOCA = ["clause_per_1000", "punct_dens", "fw_per_clause", "sent_p90", "b4", "sent_mean"]
ALL = SHAPE + LOCA


def load_arm(d: Path) -> list[str]:
    return [p.read_text(encoding="utf-8") for p in sorted(d.glob("*.md"))]


def positions(texts: list[str], H: dict, Mc: dict) -> dict[str, float]:
    fn = {n: f for n, f, _ in M.METRICS}
    out = {}
    for n in ALL:
        v = st.mean([fn[n](t) for t in texts])
        den = Mc[n] - H[n]
        out[n] = (v - H[n]) / den if den else 0.0
    return out


def main() -> int:
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    fn = {n: f for n, f, _ in M.METRICS}
    H = {n: st.mean([fn[n](d["text"]) for d in corp["human"]]) for n in ALL}
    Mc = {n: st.mean([fn[n](d["text"]) for d in corp["machine"]]) for n in ALL}

    dirs = []
    if len(sys.argv) > 1:
        dirs = [(sys.argv[1], R / sys.argv[1])]
    else:
        for d in sorted((R / "gen_v9").iterdir()):
            if d.is_dir() and list(d.glob("*.md")):
                dirs.append(("gen_v9/" + d.name, d))
        for d in sorted((R / "gen_v8").iterdir()):
            if d.is_dir() and list(d.glob("*.md")):
                dirs.append(("gen_v8/" + d.name, d))

    print("%-16s %4s " % ("臂", "n") + " ".join("%13s" % n for n in ALL)
          + " %8s %8s" % ("形状均值", "位置均值"))
    rows = []
    for name, d in dirs:
        texts = load_arm(d)
        if not texts:
            continue
        pos = positions(texts, H, Mc)
        sh = st.mean([abs(pos[n]) for n in SHAPE])
        lo = st.mean([abs(pos[n]) for n in LOCA])
        rows.append((name, len(texts), pos, sh, lo))
        print("%-16s %4d " % (name, len(texts))
              + " ".join("%13.3f" % pos[n] for n in ALL)
              + " %8.3f %8.3f" % (sh, lo))

    print("\n按**形状**（离散度）排序：")
    for name, n, pos, sh, lo in sorted(rows, key=lambda r: r[3]):
        print("  %-16s 形状 %.3f ｜位置 %.3f ｜sd %.2f long40 %.2f short15 %.2f"
              % (name, sh, lo, pos["sent_sd"], pos["long40_share"], pos["short15_share"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
