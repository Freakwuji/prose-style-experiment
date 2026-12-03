# -*- coding: utf-8 -*-
"""候选轴自检：把「顶针（每千字，span=2）」当成第 14 根轴，看它能不能加进来。

**本脚本不改任何官方文件**：不碰 `results/gate.json`、不改 `gate_axes.ALL_AXES`。
它只回答一个问题——若把顶针接进闸门，会不会像 §V3.2 1c 要求的那样「带内拆半不误杀」。

三项读数：
  1. 各语料池的逐窗口分布（刘慈欣 200、何夕/王晋康/韩松 各 120），给 P10/P50/P90；
  2. **拆半自检**（1c 口径）：每个池子随机对半分 20 次，用 A 半的 P95 当上限，
     记 B 半的误杀率；1c 的通过线是总拒绝率 ≤10%；
  3. 待检样本落点：R101 两份、R102 三份，在刘慈欣池与三个同行池里的百分位。

为什么用「只有上界」的判定：顶针是「多了不像人」，少没有代价，
所以阈值只设上界（单侧），不是双侧带。

用法：python -X utf8 code/probe_anad_axis.py [--json results/anad_axis.json]
"""
from __future__ import annotations

import argparse
import json
import random
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import h_band as HB                                            # noqa: E402
from gate_axes import CJK, MIN_CJK, WIN                        # noqa: E402
from repetition_probe import anadiplosis                        # noqa: E402

LIU = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
HEXI = ROOT / "作品" / "何夕科幻小说合集（TXT）"
WANG = ROOT / "作品" / "王晋康"
HAN = ROOT / "作品" / "韩松"

SAMPLES = {
    "R101-s1": "results/samples_r97/s1n12.md",
    "R101-s2": "results/samples_r97/s2n12.md",
    "R102-s1": "results/samples_r102/s1n13.md",
    "R102-s2": "results/samples_r102/s2n13.md",
    "R102-s1b": "results/samples_r102/s1n13b.md",
    "真人-s1": "evals/blind/r6/src/s1.txt",
    "真人-s2": "evals/blind/r6/src/s2.txt",
}


def rate(text: str) -> float:
    """顶针（span=2）每千汉字。与 audit_peers / probe_defects 同源同口径。"""
    n = max(len(CJK.findall(text)), 1)
    return anadiplosis(text) * 1000.0 / n


def windows_of(text: str, n_want: int) -> list[float]:
    """按 WIN 长度、不重叠、均匀抽 n_want 个窗口，返每窗口顶针率。"""
    step = max(WIN, (len(text) - WIN) // max(n_want * 2, 1))
    out, i = [], 0
    while len(out) < n_want and i < len(text) - WIN:
        chunk = text[i:i + WIN]
        i += step
        if len(CJK.findall(chunk)) < MIN_CJK * WIN or chunk.count("\n") < 3:
            continue
        out.append(rate(chunk))
    return out


def pool_from_dir(d: Path, n_want: int, name: str) -> list[float]:
    """把目录里的作品拼起来抽窗口（与 h_band 的装载器同一套解码/去重）。"""
    works = HB.load_files(d) if name == "何夕" else HB.load_sections(d)
    works, _ = HB.dedupe(works)
    text = "\n".join(t for _, t in works)
    return windows_of(text, n_want)


def pctl(vals: list[float], q: float) -> float:
    s = sorted(vals)
    if not s:
        return float("nan")
    k = (len(s) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def split_half_reject(vals: list[float], rounds: int = 20, q: float = 0.95,
                      seed: int = 7) -> float:
    """1c 口径：A 半定上界（P q），测 B 半被误杀的比例，多轮取平均。"""
    rng = random.Random(seed)
    rates = []
    for _ in range(rounds):
        v = list(vals)
        rng.shuffle(v)
        half = len(v) // 2
        a, b = v[:half], v[half:half * 2]
        if not a or not b:
            continue
        thr = pctl(a, q)
        rates.append(sum(1 for x in b if x > thr) / len(b))
    return st.mean(rates) if rates else float("nan")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="results/anad_axis.json")
    a = ap.parse_args()

    # 注意：**不能**把空白全删掉——窗口有效性依赖换行数（段数），删了换行会被整池过滤掉
    liu_text = LIU.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    pools = {"刘慈欣": windows_of(liu_text, 200)}
    for name, d in (("何夕", HEXI), ("王晋康", WANG), ("韩松", HAN)):
        if d.exists():
            pools[name] = pool_from_dir(d, 120, name)
        else:
            print("!! 缺语料目录 %s" % d)

    print("各池顶针（每千字）分布：")
    print("%-8s %5s %7s %7s %7s %7s %7s" % ("池", "n窗", "P10", "P50", "P90", "P95", "σ"))
    for k, v in pools.items():
        print("%-8s %5d %7.2f %7.2f %7.2f %7.2f %7.2f" % (
            k, len(v), pctl(v, .10), pctl(v, .50), pctl(v, .90), pctl(v, .95), st.pstdev(v)))

    print("\n拆半自检（1c 口径：A 半 P95 定上界，测 B 半误杀率，20 轮平均）：")
    rej = {}
    for k, v in pools.items():
        rej[k] = split_half_reject(v)
        print("  %-8s 误杀率 %.1f%%" % (k, rej[k] * 100))
    tot = sum(rej.values()) / len(rej)
    print("  总平均   %.1f%%   （1c 通过线 ≤10%%）→ %s" % (
        tot * 100, "可加" if tot <= 0.10 else "不可加"))

    print("\n待检样本落点（百分位 = 在刘慈欣 200 窗口中的位置）：")
    liu = pools["刘慈欣"]
    thr95 = pctl(liu, .95)
    print("%-9s %8s %8s %8s %8s   %s" % ("样本", "每千字", "刘分位", "何夕分位", "王晋康分位", "超 P95？"))
    rows = {}
    for k, rel in SAMPLES.items():
        p = ROOT / rel
        if not p.exists():
            continue
        v = rate(p.read_text(encoding="utf-8", errors="replace"))
        r = {"per1k": v, "pct_liu": pctl(liu, 0) if False else
             sum(1 for x in liu if x <= v) / len(liu)}
        for nm in ("何夕", "王晋康", "韩松"):
            if nm in pools:
                r["pct_" + nm] = sum(1 for x in pools[nm] if x <= v) / len(pools[nm])
        r["over_p95"] = v > thr95
        rows[k] = r
        print("%-9s %8.2f %7.0f%% %7.0f%% %8.0f%%   %s" % (
            k, v, r["pct_liu"] * 100, r.get("pct_何夕", float("nan")) * 100,
            r.get("pct_王晋康", float("nan")) * 100, "是" if r["over_p95"] else "否"))

    out = {"pools": {k: {"n": len(v), "p10": pctl(v, .10), "p50": pctl(v, .50),
                         "p90": pctl(v, .90), "p95": pctl(v, .95), "sd": st.pstdev(v)}
                     for k, v in pools.items()},
           "split_half_reject": rej, "samples": rows,
           "criterion": "顶针每千字，单侧上界 P95，1c 通过线 10%"}
    (ROOT / a.json).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s" % a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
