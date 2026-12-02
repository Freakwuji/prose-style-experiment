# -*- coding: utf-8 -*-
"""盲写转移测试评估：只量 Δ（单份口径），并按 CARD.md 预登记的规则给出判定。

不计算也不引用 1b/1c/2A/2B/3/4 任何判据。
口径：Δ = 60 维函数词均 |z|，参考池 = 刘慈欣 700–1300 字窗口；单份口径，非聚合。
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
THRESH, MED_BAR, MIN_OK = 0.885, 0.86, 3


def q(v, f):
    v = sorted(v)
    k = (len(v) - 1) * f
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def main() -> int:
    cache = json.loads((RES / "author_profile.json").read_text(encoding="utf-8"))
    vocab, mu, sd = cache["vocab"], cache["mu"], cache["sd"]
    L = author_windows(120)
    BAND = {k: (q([w[k] for w in L], .25), q([w[k] for w in L], .75)) for k in L[0]}

    rows = []
    for w in ("a", "b", "c"):
        for f in sorted((WORK / w).glob("s*.md")):
            t = f.read_text(encoding="utf-8-sig", errors="replace")
            n = len(CJK.findall(t))
            a = axes(t) or {}
            ok = sum(1 for k in BAND if k in a and BAND[k][0] <= a[k] <= BAND[k][1])
            rows.append((f"{w}/{f.name}", n, ok, float(delta(t, vocab, mu, sd))))
    if not rows:
        print("还没找到盲写文本")
        return 1

    print(f"{'样本':10s}{'汉字':>6s}{'轴(参考)':>9s}{'Delta':>8s}")
    for name, n, ok, d in rows:
        flag = "  ← 偏短，量级不可比" if n < 700 else ""
        print(f"{name:10s}{n:>6d}{ok:>9d}{d:>8.3f}{flag}")

    ds = [r[3] for r in rows]
    med, ok_n = st.median(ds), sum(1 for x in ds if x <= THRESH)
    print(f"\nn={len(ds)}  中位 {med:.3f}  最小 {min(ds):.3f}  最大 {max(ds):.3f}"
          f"  ≤{THRESH}: {ok_n}/{len(ds)}")

    print("\n预登记判定（CARD.md）：")
    if ok_n >= 5 and med <= MED_BAR:
        v = "通过 A —— 指令可转移"
    elif ok_n >= MIN_OK and med <= MED_BAR:
        v = f"通过 A'（达标 {ok_n}/5 未满，但中位 ≤{MED_BAR}）—— 指令可转移，证据偏弱"
    elif ok_n >= MIN_OK:
        v = f"通过 B —— 弱转移（达标 {ok_n}，中位 {med:.3f} > {MED_BAR}）"
    else:
        v = "失败 —— N10 的 0.836 归属于本会话的执行者，不归属于指令"
    print(f"  {v}")

    print("\n对照：本会话 N10 三份 0.822 / 0.836 / 0.853（中位 0.836，3/3 达标）")
    print("对照：作者自身窗口间 Δ 中位 0.750")
    return 0


if __name__ == "__main__":
    sys.exit(main())
