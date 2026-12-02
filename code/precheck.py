# -*- coding: utf-8 -*-
"""保形预检（precheck）：**只报 1b 侧的轴与句法/词频配额，绝不计算 Δ**。

为什么这样设计：本项目此前所有「达标」都是带 Δ 回路改出来的，Δ 同时充当了
评分尺与修改指南，于是「贴近」与「真像」不可分离。本工具把闭环拆成两步——
**写 → 预检（只保形）→ 定稿 → 最后量一次 Δ**。改字阶段看不到 Δ，就没有反推。

用法：
    python code/precheck.py results/samples_xxx/s1.md [更多文件...]
    python code/precheck.py --brief results/samples_xxx/     # 整个目录，只给总表

对照基准（作者）：分句 11.13 字 / 3.15 分句每句 / ，58.6 每千字（`clause_stats.py`）。
"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

from gate_axes import CLAUSE, CJK, SENT, axes, clean_len  # noqa: E402
from gate_calibration import author_windows  # noqa: E402

L = author_windows(120)
KEYS = list(L[0])


def q(v, f):
    v = sorted(v)
    k = (len(v) - 1) * f
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


BAND = {k: (q([w[k] for w in L], .25), q([w[k] for w in L], .75)) for k in KEYS}

# 作者每千字（`dims_of.py` 口径）
AUTH = {"，": 52.406, "。": 20.939, "的": 43.099, "就": 4.049, "以": 2.904,
        "得": 2.177, "里": 2.283, "两": 1.801, "把": 1.859, "没": 3.004,
        "还": 2.169, "着": 5.139, "也": 3.004, "但": 2.816, "这": 10.843,
        "中": 6.729, "我": 2.5, "为": 1.4}
AUTH_CLAUSE, AUTH_CPS, AUTH_COMMA = 11.13, 3.15, 58.6


def clause_stats(t: str) -> tuple[float, float, float, int]:
    flat = re.sub(r"\s", "", t)
    n = len(CJK.findall(flat))
    cl, ns = [], 0
    for s in SENT.split(flat):
        if not s:
            continue
        ns += 1
        for c in CLAUSE.findall(s):
            if CJK.search(c):
                cl.append(clean_len(c))
    return (st.mean(cl), len(cl) / max(ns, 1), flat.count("，") * 1000 / max(n, 1), n)


def report(p: Path, brief: bool) -> int:
    t = p.read_text(encoding="utf-8")
    a = axes(t)
    if not a:
        print(f"{p.name}: 轴算不出来")
        return 0
    inside = [k for k in BAND if BAND[k][0] <= a[k] <= BAND[k][1]]
    cm, cps, cz, n = clause_stats(t)
    print(f"\n=== {p.name}  汉字 {n}  轴在带 {len(inside)}/13 ===")
    if not brief:
        for k, (lo, hi) in BAND.items():
            v = a[k]
            if not (lo <= v <= hi):
                side = "↑" if v > hi else "↓"
                print(f"   带外 {side} {k:20s} {v:9.2f}  带 [{lo:7.2f},{hi:7.2f}]")
    print(f"   分句 {cm:5.2f} 字（作者 {AUTH_CLAUSE}）  "
          f"分句/句 {cps:4.2f}（{AUTH_CPS}）  ，/千字 {cz:5.1f}（{AUTH_COMMA}）")
    bad = []
    for ch, base in AUTH.items():
        r = t.count(ch) * 1000 / max(n, 1)
        if r > 2 * base:
            bad.append(f"{ch} {r:.1f}（作者 {base}）")
    print("   超 2 倍：" + ("无" if not bad else "；".join(bad)))
    return len(inside)


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    brief = "--brief" in sys.argv
    if args and Path(args[0]).is_dir():
        paths = sorted(Path(args[0]).glob("*.md"))
    else:
        paths = [Path(a) for a in args]
    print("【保形预检】Δ 未计算，也不应在此阶段查看。" if not brief else "【保形预检·总表】")
    tot = []
    for p in paths:
        tot.append((p.name, report(p, brief)))
    if brief or len(paths) > 1:
        print("\n--- 汇总 ---")
        for name, k in tot:
            print(f"  {name:16s} 轴 {k}/13")
    return 0


if __name__ == "__main__":
    sys.exit(main())
