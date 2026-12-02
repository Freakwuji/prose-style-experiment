# -*- coding: utf-8 -*-
"""盲写转移测试评估：只量 Δ（单份口径），按 CARD 预登记规则给判定。

不计算也不引用 1b/1c/2A/2B/3/4 任何判据。
用法：python code/blind_transfer.py [blindwork 下的子目录名 ...]（省略则扫全部）
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

from batch import delta  # noqa: E402
from gate_axes import CJK, axes  # noqa: E402
from gate_calibration import author_windows  # noqa: E402

RES = ROOT / "results"
WORK = ROOT / "blindwork"
THRESH = 0.885


def q(v, f):
    v = sorted(v)
    k = (len(v) - 1) * f
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def verdict(ok_n, n, med):
    if n == 0:
        return "无样本"
    if ok_n >= 3 and med <= 0.86:
        return "通过（指令可转移）"
    if ok_n >= 2 and med <= 0.90:
        return f"弱转移（达标 {ok_n}/{n}，中位 {med:.3f}）"
    return "失败"


def main() -> int:
    cache = json.loads((RES / "author_profile.json").read_text(encoding="utf-8"))
    vocab, mu, sd = cache["vocab"], cache["mu"], cache["sd"]
    L = author_windows(120)
    BAND = {k: (q([w[k] for w in L], .25), q([w[k] for w in L], .75)) for k in L[0]}

    want = sys.argv[1:] or sorted(d.name for d in WORK.iterdir() if d.is_dir())
    for w in want:
        rows = []
        for f in sorted((WORK / w).glob("s*.md")):
            t = f.read_text(encoding="utf-8-sig", errors="replace")
            n = len(CJK.findall(t))
            a = axes(t) or {}
            ok = sum(1 for k in BAND if k in a and BAND[k][0] <= a[k] <= BAND[k][1])
            rows.append((f.name, n, ok, float(delta(t, vocab, mu, sd))))
        if not rows:
            print(f"\n=== {w}：还没找到文本")
            continue
        print(f"\n=== {w}")
        print(f"{'样本':8s}{'汉字':>6s}{'轴(参考)':>9s}{'Delta':>8s}")
        for name, n, ok, d in rows:
            flag = "  ← 偏短" if n < 700 else ("  ← 偏长(Δ 会偏低)" if n > 920 else "")
            print(f"{name:8s}{n:>6d}{ok:>9d}{d:>8.3f}{flag}")
        ds = [r[3] for r in rows]
        med, ok_n = st.median(ds), sum(1 for x in ds if x <= THRESH)
        print(f"  n={len(ds)} 中位 {med:.3f} 最小 {min(ds):.3f} 最大 {max(ds):.3f}"
              f" ≤{THRESH}: {ok_n}/{len(ds)}  → {verdict(ok_n, len(ds), med)}")

    print("\n对照 N10（本会话）0.822 / 0.836 / 0.853，中位 0.836，3/3 达标")
    print("对照 盲写 v1（无函数词预算）a 1.044/0.987/1.086，c 1.125/1.095/1.164，0/6 达标，中位 1.090")
    print("对照 作者自身窗口间 Δ 中位 0.750")
    return 0


if __name__ == "__main__":
    sys.exit(main())
