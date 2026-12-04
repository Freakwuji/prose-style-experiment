# -*- coding: utf-8 -*-
"""A5 改写方差探针：同一篇内容独立改写多次，指标抖多少？

用途：判断"某指标比以前好"到底是效果，还是单次改写/单次生成的噪声。
读 results/rw_var/*.md（a1–a3 源自 gen_v5/s1，b1–b3 源自 s2），
对每个源文本算三条改写之间的极差与变异系数，并与"人机差距"对照。

判据：若某指标的改写内极差 ≥ 人机差距的一半，则单次生成的结果不可用于下结论。

用法：python -X utf8 code/rw_variance.py [--json]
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

from style_fingerprint import feats     # noqa: E402
from metrics_v2 import b4                # noqa: E402

R = ROOT / "results"
D = R / "rw_var"
CJK = lambda s: sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")   # noqa: E731
SENT = re.compile(r"[^。！？…\n]+[。！？…]*")


def metrics(t: str) -> dict:
    f = feats(t)
    ss = sorted(CJK(s) for s in SENT.findall(t))
    p90 = ss[min(len(ss) - 1, int(0.9 * (len(ss) - 1)))] if ss else 0
    return {"punct": f["punct_dens"], "sent": f["sent_mean"], "p90": p90,
            "b4": b4(t)["mean_gap"]}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--dir", default="rw_var")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    d = R / a.dir
    groups = {"srcA(s3)": sorted(d.glob("a*.md")), "srcB(s4)": sorted(d.glob("b*.md"))}
    if not any(groups.values()):
        print("缺 %s/（a1–a3、b1–b3）" % d.name)
        return 1
    human = {"punct": 0.1277, "sent": 27.812, "p90": 45.095, "b4": 7.554}
    machine = {"punct": 0.1829, "sent": 17.879, "p90": 30.405, "b4": 12.569}
    print("== A5 改写方差（每源文本 3 次独立改写）")
    print("   %-8s %-6s %8s %8s %8s %8s" % ("源", "指标", "均值", "极差", "变异系数", "人机差距"))
    out = {}
    for src, files in groups.items():
        if not files:
            continue
        rows = [metrics(p.read_text(encoding="utf-8")) for p in files]
        for k in ("punct", "sent", "p90", "b4"):
            vals = [r[k] for r in rows]
            gap = abs(machine[k] - human[k])
            rng = max(vals) - min(vals)
            cv = st.pstdev(vals) / max(1e-9, abs(st.mean(vals)))
            flag = " ← 噪声≥差距一半" if rng >= gap / 2 else ""
            print("   %-8s %-6s %8.3f %8.3f %8.3f %8.3f%s"
                  % (src, k, st.mean(vals), rng, cv, gap, flag))
            out.setdefault(k, []).append({"src": src, "mean": round(st.mean(vals), 3),
                                          "range": round(rng, 3), "cv": round(cv, 3),
                                          "gap": round(gap, 3), "noisy": rng >= gap / 2})
    print("\n   判定标准：改写内极差 ≥ 人机差距的一半 ⇒ 该指标的单次结果不可下结论。")
    noisy = [k for k, v in out.items() if any(x["noisy"] for x in v)]
    print("   噪声过大的指标：%s" % ("、".join(noisy) if noisy else "无"))
    if a.json:
        (R / ("rw_variance_%s.json" % a.dir)).write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ results/rw_variance_%s.json" % a.dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
