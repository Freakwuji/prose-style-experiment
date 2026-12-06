# -*- coding: utf-8 -*-
"""句长的搜索空间上界 + 人类锚同质性（`plans/367` 预注册的执行脚本，零调用）

Q1：全池 a_* 各臂的均句长，取最大值与其 95%CI，与人类 30.732 比。
Q2：何夕/王晋康/韩松 各自的句长与 95%CI，检查 30.732 是否同质。

用法：python -X utf8 code/qa_sentlen_bound.py
"""
from __future__ import annotations

import json
import math
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K      # noqa: E402
import h_band_lead as HB  # noqa: E402
import gen_pool_n19 as G  # noqa: E402  (read-only: 仅用 clip/TARGET 口径)

HUMAN = 30.732


def sent_len(text: str):
    ss = K.split_sents(text)
    if len(ss) < 3:
        return None
    lens = [len(K.hz(s)) for s in ss]
    lens = [x for x in lens if x > 0]
    if len(lens) < 3:
        return None
    return st.mean(lens)


def ci(xs):
    mu = st.mean(xs)
    sd = st.stdev(xs) if len(xs) > 1 else 0.0
    hw = 1.96 * sd / math.sqrt(len(xs))
    return mu, sd, hw, len(xs)


def q1():
    rows = []
    for d in sorted((ROOT / "results" / "pool_n19").glob("a_*")):
        if not d.is_dir():
            continue
        files = [f for f in sorted(d.glob("s*c*.md")) if ".skel" not in f.name and ".meta" not in f.name]
        if len(files) < 20:
            continue
        vals = [sent_len(f.read_text(encoding="utf-8-sig")) for f in files]
        vals = [v for v in vals if v is not None]
        if len(vals) < 20:
            continue
        m = re.match(r"s(\d+)c", files[0].name)
        rows.append((d.name, int(m.group(1)) if m else 0, *ci(vals)))
    rows.sort(key=lambda r: -r[2])
    print("=== Q1 全池句长（按均句长降序，前 12）===")
    print("%-26s %-3s %8s %8s %8s %5s %-18s" % ("臂", "场景", "均句长", "SD", "95%CI半宽", "篇", "CI"))
    for tag, sc, mu, sd, hw, n in rows[:12]:
        print("%-26s %-3d %8.2f %8.2f %8.2f %5d [%.2f, %.2f]"
              % (tag, sc, mu, sd, hw, n, mu - hw, mu + hw))
    m = rows[0]
    print("\n全池最高臂：%s（场景%d）均 %.2f，95%%CI 上界 %.2f；人类 %.3f"
          % (m[0], m[1], m[2], m[2] + m[4], HUMAN))
    if m[2] + m[4] < HUMAN:
        print("判决 Q1：**全池在已测配方/现有材料下达不到人类句长**（CI 上界 %.2f < %.2f）"
              % (m[2] + m[4], HUMAN))
    else:
        print("判决 Q1：**可达**——最高臂 CI 上界 %.2f ≥ 人类 %.2f，须推翻 plans/366 §九 的说法。"
              % (m[2] + m[4], HUMAN))
    print("\n全池分布：最低 %.2f  中位 %.2f  最高 %.2f（臂数 %d）"
          % (rows[-1][2], st.median([r[2] for r in rows]), rows[0][2], len(rows)))
    return rows


def q2():
    print("\n=== Q2 人类锚按作者拆开 ===")
    print("%-8s %8s %8s %8s %5s %-18s" % ("作者", "均句长", "SD", "CI半宽", "篇", "CI"))
    out = []
    for nm, (mode, d) in HB.PEERS.items():
        works = HB.load_files(d) if mode == "files" else HB.load_sections(d)
        vals = []
        for stem, t in works:
            c = G.clip(t, G.TARGET) if hasattr(G, "TARGET") else t
            if len(K.hz(c)) >= 600:
                v = sent_len(c)
                if v is not None:
                    vals.append(v)
            if len(vals) >= 40:
                break
        if len(vals) < 3:
            print("%-8s 样本不足(%d)" % (nm, len(vals)))
            continue
        mu, sd, hw, n = ci(vals)
        out.append((nm, mu, hw, n))
        print("%-8s %8.2f %8.2f %8.2f %5d [%.2f, %.2f]" % (nm, mu, sd, hw, n, mu - hw, mu + hw))
    if len(out) >= 2:
        spread = max(o[1] for o in out) - min(o[1] for o in out)
        mean_hw = st.mean(o[2] for o in out)
        print("\n作者间极差 %.2f，各作者 CI 半宽均值 %.2f ⇒ 阈值 %.2f"
              % (spread, mean_hw, 2 * mean_hw))
        print("判决 Q2：%s"
              % ("**人类锚异质**，30.73 须改成按作者分别引用" if spread > 2 * mean_hw
                 else "**人类锚基本同质**，30.73 可作单一锚点"))
    return out


if __name__ == "__main__":
    q1()
    q2()
