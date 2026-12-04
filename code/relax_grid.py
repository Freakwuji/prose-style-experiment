# -*- coding: utf-8 -*-
"""八轴命中对约束的敏感度：几档口径下每场景能筛出几份。

目的：plans/140 说「Bc 与 C2 是主导失败轴、场景 1 结构性不相容」，
那么放宽这两条能不能凑出「每场景 5 份」的可用臂？逐档试。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K            # noqa: E402
import cue_detect as C          # noqa: E402
import defect_axes as D         # noqa: E402
from check_rounds import ci_rate   # noqa: E402
from defect_axes import hz      # noqa: E402

H = {"O3c": 55.9, "O3": 636.2, "S1": 40.0, "C2": 128.1, "C": 1.39, "Bc": 1.99, "ci": 58.3}
DIRS = ("v4", "v4g", "v4h", "v5_51fam")


def feat(t: str) -> dict:
    g = lambda k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)  # noqa: E731
    ss = K.split_sents(t)
    return {"O3c": K.char_overlap("".join(ss[:20]))["O3c"] if len(ss) >= 20 else K.char_overlap(t)["O3c"],
            "O3": K.rates(t)["O3"], "S1": K.rates(t)["S1"], "C2": g("C2"), "C3": g("C3"),
            "C": D.rates(t)["C"], "Bc": D.rates(t)["Bc"], "ci": ci_rate(t), "len": len(hz(t))}


rows = []
for d in DIRS:
    for p in sorted((ROOT / "results" / "pool_n19" / d).glob("s*c*.md")):
        f = feat(p.read_text(encoding="utf-8-sig"))
        f["scene"] = p.name[1]
        rows.append(f)
print("总池：%d 份（C3=0 且 600≤len≤900 的干净池另行统计）" % len(rows))

GRID = [
    ("严格", dict(o3c=(45, 68), c2min=90, cmax=2.2, bcmax=2.6, ci=(50, 68))),
    ("C 放宽到 2.6", dict(o3c=(45, 68), c2min=90, cmax=2.6, bcmax=2.6, ci=(50, 68))),
    ("C/Bc 放宽", dict(o3c=(45, 68), c2min=90, cmax=2.6, bcmax=2.8, ci=(50, 68))),
    ("再放 C2≥80", dict(o3c=(43, 68), c2min=80, cmax=2.8, bcmax=2.8, ci=(48, 70))),
    ("O3c 放到 40", dict(o3c=(40, 70), c2min=80, cmax=2.8, bcmax=2.8, ci=(48, 70))),
]
for name, g in GRID:
    for scene_gate in (True, False):
        hits = [r for r in rows
                if r["C3"] == 0 and 600 <= r["len"] <= 900
                and g["o3c"][0] <= r["O3c"] <= g["o3c"][1]
                and r["C2"] >= g["c2min"] and r["C"] <= g["cmax"]
                and r["Bc"] <= g["bcmax"] and g["ci"][0] <= r["ci"] <= g["ci"][1]]
        per = {s: sum(1 for r in hits if r["scene"] == s) for s in "12345"}
        label = name + ("（含场景1）" if scene_gate else "（排除场景1）")
        ok = all(per[s] >= 5 for s in ("2345")) if not scene_gate else all(per[s] >= 5 for s in "12345")
        print("%-22s 命中 %3d ｜ %s ｜ 可凑齐每场景5份：%s"
              % (label, len(hits), " ".join("%s:%d" % (k, v) for k, v in per.items()), "是" if ok else "否"))
