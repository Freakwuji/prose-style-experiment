# -*- coding: utf-8 -*-
"""`plans/395`：中段窗口里"人类两者兼得"是否还成立（零调用）。

用法：python -X utf8 code/qa_p3_midwin.py
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS                              # noqa: E402
import build_pool_specs as BPS                         # noqa: E402
import cohesion as K                                   # noqa: E402
import h_band_lead as HB                               # noqa: E402
import qa_p3_cvgate as G                               # noqa: E402
from qa_p3_other_genre import windows                  # noqa: E402

SEPS = "，、；：,;:"
FLOOR = 0.496
CACHE = ROOT / "results" / "qa_p3_docs.json"


def pear(a, b):
    ma, mb = st.mean(a), st.mean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5
    return num / den if den else 0.0


def main() -> int:
    mids = []
    for name in HB.PEERS:                      # 在**全文**上取中段窗（不在已截断片段上取）
        kind, root = HB.PEERS[name]
        pairs = HB.load_files(root) if kind == "files" else HB.load_sections(root)
        for _, t in [p for p in pairs if len(K.hz(p[1])) >= 2000][:8]:
            mids.extend(windows(t))
    print("中段窗 %d" % len(mids))
    if not mids:
        return 1

    M = [(G.edge_cv(w, SEPS), K.rates(w)["S1"]) for w in mids]
    O = [(G.edge_cv(BPS.clip(t, 680), SEPS), BS.feat(BPS.clip(t, 680))["S1"])
         for t in BPS.human_anchors(40)]

    def show(name, xs):
        e = [x[0] for x in xs]
        s = [x[1] for x in xs]
        print("  %-10s n=%3d  edge_cv 均%.3f 中%.3f ｜ S1 均%.2f 中%.2f ｜ r=%.3f"
              % (name, len(xs), st.mean(e), st.median(e), st.mean(s), st.median(s), pear(e, s)))

    print("\n=== 两种人类参照 ===")
    show("中段窗", M)
    show("开篇锚段", O)

    mach = json.loads(CACHE.read_text(encoding="utf-8"))["rows"]
    hi = [r for r in mach if r["ecv"] >= FLOOR]
    print("  机器高分组 n=%d S1 均 %.2f" % (len(hi), st.mean([r["S1"] for r in hi])))

    s1_mid = st.median([x[1] for x in M])
    print("\nJ1：中段人类 S1 中位 %.2f vs 机器高分组 28.23 ⇒ %s"
          % (s1_mid, "兼得在两种参照下都成立" if s1_mid >= 28.2
             else "**393 的\"人类兼得\"只在开篇成立，须加限定**"))
    hm = [x for x in M if x[0] >= FLOOR]
    if hm:
        print("    中段里 edge_cv≥0.496 的 %d 条：S1 均 %.2f 中 %.2f"
              % (len(hm), st.mean([x[1] for x in hm]), st.median([x[1] for x in hm])))
    d = st.median([x[0] for x in M]) - st.median([x[0] for x in O])
    print("J2：edge_cv 中段 vs 开篇 Δ=%+.3f ⇒ %s" % (d,
          "该轴也随窗口漂移" if abs(d) > 0.06 else "该轴窗口间稳定"))
    r = pear([x[0] for x in M], [x[1] for x in M])
    print("J3：中段内 edge_cv~S1 r=%.3f ⇒ %s" % (r,
          "人类自己也在权衡" if r < -0.5 else "人类内部无强权衡"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
