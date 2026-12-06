# -*- coding: utf-8 -*-
"""H2 预演：代码层句边界截断能把成品率抬到多少（只读，零调用）。

背景：`plans/340` 定位主瓶颈是长度门（生成只有 69–70% 落在 600–900），
而 `plans/327` 已证提示词层三种长度控制全败 ⇒ "H2 代码层强制截断"被列为交接项。

本脚本**不调模型**，直接在既有正文上模拟 H2：
  · 按句切分（`cohesion.split_sents`，与指标同口径）
  · 顺序累加句子，直到再加一句就超过目标长度 `--target`（默认 750，带中点）
  · 对截断后的文本重算 `feat`，再算三档

回答的唯一问题：**"若长度由代码保证，成品率会是多少？"**
注意：这是**上限预演**，不是可交付的成品——截断会切掉结尾，语义完整性不在指标里。

用法：
  python -X utf8 code/qa_trunc.py --target 750 --min 100
"""
from __future__ import annotations

import argparse
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS  # noqa: E402
import cohesion as K       # noqa: E402
import qa_metrics as Q     # noqa: E402

H_O3C = 55.9
LO, HI = 0.7 * H_O3C, 1.4 * H_O3C
HUMAN_CLEAN, HUMAN_STRICT = 76.7, 42.6


def truncate(text: str, target: int) -> str:
    sents = K.split_sents(text)
    out, n = [], 0
    for s in sents:
        add = len(BS.hz(s))
        if out and n + add > target:
            break
        out.append(s)
        n += add
    return "\n".join(out) if out else text


def rates(fs):
    n = len(fs)
    gate = 100.0 * sum(1 for f in fs if Q.len_ok(f)) / n
    clean = 100.0 * sum(1 for f in fs if Q.clean(f)) / n
    srt = 100.0 * sum(1 for f in fs if Q.len_ok(f) and f["C3"] == 0 and LO <= f["O3c"] <= HI) / n
    return gate, clean, srt


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=750)
    ap.add_argument("--min", type=int, default=100)
    a = ap.parse_args()

    base = ROOT / "results" / "pool_n19"
    rows = []
    for d in sorted(base.glob("a_*")):
        if not d.is_dir():
            continue
        texts = []
        for f in sorted(d.glob("s*c*.md")):
            if ".skel" in f.name or ".meta" in f.name:
                continue
            texts.append(f.read_text(encoding="utf-8-sig"))
        if len(texts) < a.min:
            continue
        before = [BS.feat(t) for t in texts]
        after = [BS.feat(truncate(t, a.target)) for t in texts]
        g0, c0, s0 = rates(before)
        g1, c1, s1 = rates(after)
        rows.append(dict(tag=d.name, n=len(texts), target=a.target,
                         gate0=g0, clean0=c0, strict0=s0,
                         gate1=g1, clean1=c1, strict1=s1,
                         o3c0=st.median([f["O3c"] for f in before]),
                         o3c1=st.median([f["O3c"] for f in after])))

    rows.sort(key=lambda r: -r["strict1"])
    print("人类上限：干净稿 %.1f%%　三档严格 %.1f%%　（截断目标 %d 汉字）\n"
          % (HUMAN_CLEAN, HUMAN_STRICT, a.target))
    print("%-26s %5s %7s %7s %8s %8s %7s"
          % ("臂", "n", "严格前", "严格后", "干净后", "O3c前", "O3c后"))
    for r in rows[:12]:
        print("%-26s %5d %7.1f %7.1f %8.1f %8.2f %7.2f"
              % (r["tag"], r["n"], r["strict0"], r["strict1"],
                 r["clean1"], r["o3c0"], r["o3c1"]))

    if rows:
        s0 = st.median([r["strict0"] for r in rows])
        s1 = st.median([r["strict1"] for r in rows])
        print("\n中位：严格 %.1f%% → %.1f%%（+%.1fpp）；占人类上限 %.0f%% → %.0f%%"
              % (s0, s1, s1 - s0, 100 * s0 / HUMAN_STRICT, 100 * s1 / HUMAN_STRICT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
