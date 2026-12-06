# -*- coding: utf-8 -*-
"""`edge_cv` 在 40+ 配方 / 4 场景上的不变性（`plans/383` 执行脚本，零调用）。

每臂取前 200 篇（文件名序），逐篇算 `edge_cv`，臂级取中位数。

用法：python -X utf8 code/qa_p3_invariance.py
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_p3_intra as P  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
CAP = 200
HUMAN_REF = 0.540
SCENE_RE = re.compile(r"^s(\d+)c\d+\.md$")


def main() -> int:
    arms = {}
    for d in sorted(POOL.glob("a_*")):
        if not d.is_dir():
            continue
        fs = [f for f in sorted(d.glob("s*c*.md")) if ".skel" not in f.name and ".meta" not in f.name]
        if len(fs) < 60:
            continue
        fs = fs[:CAP]
        vals, scene = [], None
        for f in fs:
            m = SCENE_RE.match(f.name)
            if m and scene is None:
                scene = int(m.group(1))
            vals.append(P.feats(f.read_text(encoding="utf-8-sig"))["edge_cv"])
        mp = next(iter(d.glob("*.meta.json")), None)
        meta = {}
        if mp:
            try:
                meta = json.loads(mp.read_text(encoding="utf-8-sig"))
            except Exception:
                meta = {}
        arms[d.name] = dict(med=st.median(vals), n=len(vals), scene=scene,
                            fill=str(meta.get("fill", "?"))[:28])

    meds = {k: v["med"] for k, v in arms.items()}
    lo, hi = min(meds.values()), max(meds.values())
    print("臂数 %d（文档 %d，每臂上限 %d）" % (len(arms), sum(v["n"] for v in arms.values()), CAP))
    print("臂级 edge_cv 中位数：min %.3f  中位 %.3f  max %.3f  极差 %.3f"
          % (lo, st.median(list(meds.values())), hi, hi - lo))
    print("人类参考线 %.3f" % HUMAN_REF)

    best = min(meds, key=lambda k: abs(meds[k] - HUMAN_REF))
    print("\n最接近人类的臂：%s  中位 %.3f（距 %.3f）  n=%d  scene=%s"
          % (best, meds[best], abs(meds[best] - HUMAN_REF), arms[best]["n"], arms[best]["scene"]))
    lo5 = [k for k, v in meds.items() if 0.50 <= v <= 0.58]
    print("落在人类带 [0.50,0.58] 的臂数：%d" % len(lo5))

    byscene = {}
    for k, v in arms.items():
        byscene.setdefault(str(v["scene"]), []).append(v["med"])
    print("\n=== J3 场景分解 ===")
    for s in sorted(byscene):
        xs = byscene[s]
        print("  场景 %-2s 臂 %2d  中位 %.3f  范围 [%.3f, %.3f]  极差 %.3f"
              % (s, len(xs), st.median(xs), min(xs), max(xs), max(xs) - min(xs)))
    s_meds = [st.median(xs) for xs in byscene.values()]
    within = max(max(xs) - min(xs) for xs in byscene.values())
    print("  场景间中位极差 %.3f / 场景内极差最大 %.3f" % (max(s_meds) - min(s_meds), within))

    j1 = (hi - lo)
    print("\nJ1：全池极差 %.3f ⇒ %s" %
          (j1, "提示词几乎推不动（≤0.10）" if j1 <= 0.10 else
           ("随配方大幅移动（>0.20）" if j1 > 0.20 else "未能证明")))
    print("J2：%s（最接近的臂距人类 %.3f，落带臂数 %d）" %
          ("配方无法把机器拉到人类水平" if not lo5 else "有臂落进人类带",
           abs(meds[best] - HUMAN_REF), len(lo5)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
