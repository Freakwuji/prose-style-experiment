# -*- coding: utf-8 -*-
"""每 beat 句数与"句数×句长"乘积分解（零调用）。

背景：骨架提示词把 beat 数**固定为 7**（`gen_pool_n19.py` L88/93/101 "拆成 7 个 beat"），
填句规则是「每 beat 2–3 句」（base）、`dense` 覆盖为「1–2 句」。
若模型遵守，全篇应为 **7–21 句**；但 `plans/359` 实测 28–44 句 ⇒ 需量化"实际每 beat 几句"。

并给出：`len ≈ 句数 × 句长` 的乘积分解，看"落在 600 以下"是不是乘积刚好压线所致。

用法：python -X utf8 code/qa_beat_ratio.py --min 60
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS  # noqa: E402
import cohesion as K       # noqa: E402

BEATS = 7


def arm_meta(d: Path) -> dict:
    p = next(iter(d.glob("*.meta.json")), None)
    if not p:
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, default=60)
    a = ap.parse_args()

    cells: dict[tuple, list] = {}
    for d in sorted((ROOT / "results" / "pool_n19").glob("a_*")):
        if not d.is_dir() or re.search(r"v1|v2", d.name):
            continue
        meta = arm_meta(d)
        parts = [p for p in (meta.get("fill") or "").split(",") if p.strip()]
        files = [f for f in sorted(d.glob("s*c*.md")) if ".skel" not in f.name and ".meta" not in f.name]
        if len(files) < a.min:
            continue
        m = re.match(r"s(\d+)c", files[0].name) if files else None
        if not m:
            continue
        key = (int(m.group(1)), "dense" in parts, meta.get("skel") or "?")
        for f in files:
            t = f.read_text(encoding="utf-8-sig")
            ln = len(BS.hz(t))
            ns = len(K.split_sents(t))
            if ns < 1 or ln < 1:
                continue
            cells.setdefault(key, []).append((ln, ns))

    print("beat 数固定为 %d（骨架提示词）。规格：base「每 beat 2–3 句」⇒ 14–21 句；dense「1–2 句」⇒ 7–14 句。\n"
          % BEATS)
    print("%-4s %-8s %-6s %5s %8s %9s %10s %12s %9s"
          % ("场景", "配方", "骨架", "篇数", "均句数", "每beat句数", "均句长", "乘积=均长?", "实测均长"))
    for key in sorted(cells):
        recs = cells[key]
        if len(recs) < 100:
            continue
        n = len(recs)
        mns = sum(r[1] for r in recs) / n
        mln = sum(r[0] for r in recs) / n
        mcps = sum(r[0] / r[1] for r in recs) / n
        scene, dense, skel = key
        print("%-4d %-8s %-6s %5d %8.2f %9.2f %10.2f %12.0f %9.1f"
              % (scene, "含dense" if dense else "去dense", skel, n,
                 mns, mns / BEATS, mcps, mns * mcps, mln))

    # 汇总：含/去 dense 的每 beat 句数
    print("")
    for dense in (True, False):
        vals = [cells[k] for k in cells if k[1] is dense and len(cells[k]) >= 100]
        if not vals:
            continue
        allrec = [r for v in vals for r in v]
        n = len(allrec)
        mns = sum(r[1] for r in allrec) / n
        mcps = sum(r[0] / r[1] for r in allrec) / n
        print("%s：均 %.2f 句（每 beat %.2f 句）· 均句长 %.2f 字 · 乘积 %.0f（实测均长 %.0f）"
              % ("含 dense" if dense else "去 dense", mns, mns / BEATS, mcps, mns * mcps,
                 sum(r[0] for r in allrec) / n))
    print("\n规格上限：base 21 句／dense 14 句。若实测远超，则该规格**未被遵守**。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
