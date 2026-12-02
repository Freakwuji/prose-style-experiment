# -*- coding: utf-8 -*-
"""保形预检（precheck）：**只报 1b 侧的轴与句法/词频/语气配额，绝不计算 Δ**。

为什么这样设计：本项目此前所有「达标」都是带 Δ 回路改出来的，Δ 同时充当了
评分尺与修改指南，于是「贴近」与「真像」不可分离。本工具把闭环拆成两步——
**写 → 预检（只保形）→ 定稿 → 最后量一次 Δ**。改字阶段看不到 Δ，就没有反推。

v2（r71）：新增语气缺口一栏——句长分布（P10/P50/P90）、引语%、比喻、？ ！ … 她。
这六项都不在 13 轴里，却是 §13 测出来最大的「不像人」来源。

用法：
    python code/precheck.py results/samples_xxx/s1.md [更多文件...]
    python code/precheck.py --brief results/samples_xxx/     # 整个目录，只给总表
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

# 作者每千字（`dims_of.py` / `voice_gaps.py` 口径）
AUTH = {"，": 52.406, "。": 22.55, "的": 43.099, "就": 4.049, "以": 2.904,
        "得": 2.177, "里": 2.283, "两": 1.801, "把": 1.859, "没": 3.004,
        "还": 2.169, "着": 5.139, "也": 3.004, "但": 2.816, "这": 10.843,
        "中": 6.729, "我": 2.5, "为": 1.4}
AUTH_CLAUSE, AUTH_CPS, AUTH_SENT = 11.13, 3.15, 35.12
AUTH_P10, AUTH_P50, AUTH_P90 = 7.0, 30.0, 68.0
AUTH_QUOTE, AUTH_SIM = 15.11, 3.03
AUTH_TONE = {"？": 2.28, "！": 2.55, "…": 2.80, "她": 2.76}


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


def voice(t: str) -> dict:
    flat = re.sub(r"\s", "", t)
    k = max(len(CJK.findall(flat)), 1)
    lens = [clean_len(s) for s in SENT.split(flat) if s.strip()]
    qc = sum(len(m.group(1)) for m in re.finditer(r"[“\"]([^”\"]{0,160})[”\"]", flat))
    return {
        "sent": st.mean(lens), "p10": q(lens, .10), "p50": q(lens, .50),
        "p90": q(lens, .90), "dot": flat.count("。") * 1000 / k,
        "quote": qc * 100 / k,
        "sim": len(re.findall(r"像|如同|仿佛|好似", flat)) * 1000 / k,
        **{c: flat.count(c) * 1000 / k for c in AUTH_TONE},
    }


def report(p: Path, brief: bool) -> int:
    t = p.read_text(encoding="utf-8")
    a = axes(t)
    if not a:
        print(f"{p.name}: 轴算不出来")
        return 0
    inside = [k for k in BAND if BAND[k][0] <= a[k] <= BAND[k][1]]
    cm, cps, cz, n = clause_stats(t)
    v = voice(t)
    print(f"\n=== {p.name}  汉字 {n}  轴在带 {len(inside)}/13 ===")
    if not brief:
        for k, (lo, hi) in BAND.items():
            if not (lo <= a[k] <= hi):
                side = "↑" if a[k] > hi else "↓"
                print(f"   带外 {side} {k:20s} {a[k]:9.2f}  带 [{lo:7.2f},{hi:7.2f}]")
    print(f"   分句 {cm:5.2f}（作者 {AUTH_CLAUSE}） 分句/句 {cps:4.2f}（{AUTH_CPS}）"
          f" ，/千字 {cz:5.1f}（{AUTH['，']}）")
    print(f"   句长 P10 {v['p10']:5.1f}（{AUTH_P10}） P50 {v['p50']:5.1f}（{AUTH_P50}）"
          f" P90 {v['p90']:5.1f}（{AUTH_P90}） 。/千字 {v['dot']:5.1f}（{AUTH['。']}）")
    print(f"   引语 {v['quote']:5.2f}%（作者 {AUTH_QUOTE}） 比喻 {v['sim']:5.2f}/千字（{AUTH_SIM}）")
    print(f"   语气 ？{v['？']:.2f} ！{v['！']:.2f} …{v['…']:.2f} 她{v['她']:.2f}"
          f"（作者 2.28/2.55/2.80/2.76）")
    miss = [c for c in AUTH_TONE if v[c] == 0]
    if miss:
        print(f"   ★ 语气缺位：{' '.join(miss)}（全 0）")
    if v["quote"] < 8:
        print(f"   ★ 引语过低：{v['quote']:.2f}%（作者 {AUTH_QUOTE}%）")
    if v["p90"] < 55:
        print(f"   ★ 缺长句：P90 {v['p90']:.1f}（作者 {AUTH_P90}）")
    bad = [f"{ch} {t.count(ch) * 1000 / max(n, 1):.1f}（作者 {b}）"
           for ch, b in AUTH.items() if t.count(ch) * 1000 / max(n, 1) > 2 * b]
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
