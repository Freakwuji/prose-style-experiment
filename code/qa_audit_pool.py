# -*- coding: utf-8 -*-
"""`plans/398`：补 `396`/`397` 的最后两个盲区——`383` 的臂级极差、`389` 的四区稳定性。

用法：python -X utf8 code/qa_audit_pool.py
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K                                         # noqa: E402
import qa_p3_cvgate as G                                     # noqa: E402
from qa_p3_register import zone_windows                      # noqa: E402
from qa_p3_webnovel import CORPORA, read_any                 # noqa: E402

SEPS = "，、；：,;:"
TOL = 0.012
res = []


def chk(label, got, want, tol=TOL):
    ok = abs(got - want) <= tol
    res.append((ok, label))
    print("%s %-44s 实得 %s  期望 %s" % ("PASS" if ok else "**漂移**", label,
          ("%.1f" % got) if abs(got) > 5 else ("%.3f" % got), ("%.1f" % want) if abs(want) > 5 else ("%.3f" % want)))
    return ok


def main() -> int:
    rows = json.loads((ROOT / "results" / "qa_p3_docs.json").read_text(encoding="utf-8"))["rows"]
    by = {}
    for r in rows:
        by.setdefault(r["arm"], []).append(r["ecv"])
    arms = {a: st.median(v) for a, v in by.items() if len(v) >= 60}
    vals = sorted(arms.values())
    print("臂 %d 条（每臂 %d–%d 篇）" % (len(arms), min(len(v) for v in by.values()), max(len(v) for v in by.values())))
    chk("383 臂数", len(arms), 73, 1)
    chk("383 臂中位 最小", vals[0], 0.378)
    chk("383 臂中位 中位", st.median(vals), 0.400)
    chk("383 臂中位 最大", vals[-1], 0.450)
    chk("383 臂中位极差", vals[-1] - vals[0], 0.072)
    inband = [a for a, v in arms.items() if 0.50 <= v <= 0.58]
    chk("383 落入人类带的臂数", len(inband), 0, 1)
    top = max(arms, key=arms.get)
    print("     最高臂 %s = %.3f（383 记 a_p28_s4_base 0.450）" % (top, arms[top]))
    for scene in (1, 2, 3, 4):
        g = [r["ecv"] for r in rows if r["scene"] == scene]
        am = {a: st.median(v) for a, v in by.items() if v and scene in {r["scene"] for r in rows if r["arm"] == a}}
        print("     场景 %d：篇级中位 %.3f ／ 臂中位中位 %.3f（%d 臂）"
              % (scene, st.median(g), st.median(list(am.values())), len(am)))

    print()
    for name, p in CORPORA.items():
        if not p.exists():
            continue
        zs = zone_windows(read_any(p))
        meds = [st.median([G.edge_cv(w, SEPS) for w in zs[z]]) for z in sorted(zs)]
        all120 = [G.edge_cv(w, SEPS) for z in sorted(zs) for w in zs[z]]
        short = name[:5]
        chk("389 %s 四区极差" % short, max(meds) - min(meds), 0.036)
        chk("389 %s 120 窗中位" % short, st.median(all120), 0.516 if "神秘" in name else 0.496)

    bad = [r for r in res if not r[0]]
    print("\n合计 %d 项，通过 %d，漂移 %d" % (len(res), len(res) - len(bad), len(bad)))
    if bad:
        print("漂移项：" + "；".join(b[1] for b in bad))
        return 2
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
