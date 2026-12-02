# -*- coding: utf-8 -*-
"""R52：r44 vs c 的"具体事实"问句（机制检查的对照）
R53：定性线索滴定 —— 把 r44 的句子按 0/25/50/75/100% 混入 t，双侧 2AFC

R53 设计：对每个配对，取 t 的 480 字窗口为底，按比例 f 把句子替换为 r44 同题窗口的句子，
与"纯 t"比较。f=0 是同一文本（位置对照，应 ≈50%），f=1 是纯 r44（应 ≈84%，复现 R41）。
读数为「混入 f 的文本 胜 纯 t 的比例」，双侧呈现。
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402
import program_r53 as P  # noqa: E402
from scipy.stats import binomtest  # noqa: E402

S = {"S": "下面两段中文小说片段，哪一段包含更多具体、可核验的事实或细节？只回答 A 或 B。"}
LEVELS = (0.0, 0.25, 0.5, 0.75, 1.0)


def r52(doc):
    pairs = P.build_pairs(P.r44_files(), P.cfiles(), n_per=2, limit=16)
    P.run(doc, "R52", pairs, S, "deepseek-flash", "r44")


def mix(base: str, donor: str, f: float) -> str:
    bs = [s for s in G.SENT.split(base) if s.strip()]
    ds = [s for s in G.SENT.split(donor) if s.strip()]
    if not bs or not ds:
        return base
    k = int(round(f * len(bs)))
    if k == 0:
        return "".join(bs)
    if k >= len(bs):
        return "".join(bs)
    # 用 donor 的句子等距替换 base 的 k 句
    out = list(bs)
    for j in range(k):
        bi = int(round(j * (len(bs) - 1) / max(k - 1, 1)))
        di = int(round(j * (len(ds) - 1) / max(k - 1, 1)))
        out[bi] = ds[di]
    return "".join(out)


def r53(doc):
    pairs = P.build_pairs(P.r44_files(), P.tfiles(), n_per=2, limit=12)
    for key, rt, tt in pairs:
        for f in LEVELS:
            mixed = mix(tt, rt, f)
            for order in ("AB", "BA"):
                k = f"{key}|f{int(f*100)}|{order}"
                if P.get(doc, "R53", k) is not None:
                    continue
                a, b = (mixed, tt) if order == "AB" else (tt, mixed)
                P.put(doc, "R53", k, {"pick": P.letter(P.ask(f"{P.FRAMES['L']}\n\n【A】\n{a}\n\n【B】\n{b}")),
                                      "left_is_A": order == "AB"})
                time.sleep(1.2)
    print("\n=== R53 定性线索滴定（左臂=混入 f 的文本，右臂=纯 t）===")
    for f in LEVELS:
        aw = an = bw = bn = 0
        for k, v in doc["data"].get("R53", {}).items():
            if not isinstance(v, dict) or f"|f{int(f*100)}|" not in k or v.get("pick") not in ("A", "B"):
                continue
            won = (v["pick"] == "A") if v["left_is_A"] else (v["pick"] == "B")
            if v["left_is_A"]:
                an += 1; aw += won
            else:
                bn += 1; bw += won
        n = an + bn
        if not n:
            continue
        est = (((aw / an) if an else 0) + ((bw / bn) if bn else 0)) / ((bool(an) + bool(bn)) or 1)
        kk = int(round(est * n))
        p = binomtest(kk, n, .5, alternative="greater").pvalue
        print(f"  f={f:.2f}: A位 {aw}/{an}  B位 {bw}/{bn}  胜率 {est:.1%}  n={n}  p={p:.4f}")


if __name__ == "__main__":
    rounds = sys.argv[1:] or ["R52", "R53"]
    doc = P.load()
    for r in rounds:
        fn = {"R52": r52, "R53": r53}.get(r)
        if fn:
            fn(doc)
