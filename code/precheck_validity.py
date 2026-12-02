# -*- coding: utf-8 -*-
"""预检能不能替代 Δ？——13 轴在带数 vs Δ（现算，读 author_profile 缓存）。

如果「轴在带数」与 Δ 负相关（轴越整齐、Δ 越小），precheck 就是一个
**不触发 Δ 回路的有效代理**：改字阶段看它而不看 Δ，不算作弊。
若相关很弱，则「保形」与「贴近」是两件事，N9 的 s1（13/13 且 0.755）更像运气。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

from batch import delta  # noqa: E402
from gate_axes import axes  # noqa: E402
from gate_calibration import author_windows  # noqa: E402

RES = ROOT / "results"
DIRS = ["samples_r26", "samples_r36", "samples_r38", "samples_r41",
        "samples_r46", "samples_r51", "samples_r58", "samples_r71"]


def q(v, f):
    v = sorted(v)
    k = (len(v) - 1) * f
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def spearman(x, y):
    def rank(a):
        s = sorted(range(len(a)), key=lambda i: a[i])
        r = [0.0] * len(a)
        for pos, i in enumerate(s):
            r[i] = pos + 1.0
        return r
    rx, ry = rank(x), rank(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** .5
    return num / den if den else 0.0


def main() -> int:
    cache = json.loads((RES / "author_profile.json").read_text(encoding="utf-8"))
    vocab, mu, sd = cache["vocab"], cache["mu"], cache["sd"]
    L = author_windows(120)
    BAND = {k: (q([w[k] for w in L], .25), q([w[k] for w in L], .75)) for k in L[0]}

    rows = []
    for name in DIRS:
        for f in sorted((RES / name).glob("*.md")):
            t = f.read_text(encoding="utf-8-sig")
            a = axes(t)
            if not a:
                continue
            ok = sum(1 for k in BAND if BAND[k][0] <= a[k] <= BAND[k][1])
            d = delta(t, vocab, mu, sd)
            rows.append((name, f.name, ok, float(d)))
    if not rows:
        print("没有样本")
        return 0
    print(f"样本 {len(rows)} 份，跨 {len({r[0] for r in rows})} 个目录")
    print(f"{'目录':13s}{'文件':12s}{'轴':>4s}{'Delta':>8s}")
    for d, n, ok, x in rows:
        print(f"{d:13s}{n[:11]:12s}{ok:>4d}{x:>8.3f}")

    r = spearman([x[2] for x in rows], [x[3] for x in rows])
    print(f"\nSpearman(轴在带数, Δ) = {r:+.3f}   n={len(rows)}")
    print("负值 → 轴越整齐 Δ 越小，预检可当 Δ 的无回路代理；近 0 → 保形与贴近是两件事。")

    print("\nΔ 最小五份：")
    for d, n, ok, x in sorted(rows, key=lambda z: z[3])[:5]:
        print(f"  {x:.3f}  轴 {ok:>2d}/13  {d}/{n}")
    print("Δ 最大三份：")
    for d, n, ok, x in sorted(rows, key=lambda z: -z[3])[:3]:
        print(f"  {x:.3f}  轴 {ok:>2d}/13  {d}/{n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
