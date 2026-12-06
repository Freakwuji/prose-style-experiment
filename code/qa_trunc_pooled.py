# -*- coding: utf-8 -*-
"""H2 截断的**同配置合并**版本：把「29.2% 是单臂」这个 max-of-k 隐患补掉（零调用）。

`plans/341` 的头号数字"截断后最佳 19.2% → 29.2%"来自**单臂** `a_p18_s3_nodense`（n=120）。
按 `plans/350` 的教训，单臂最佳值可能是选择偏倚。本脚本按配置（fill+skel+场景）把同组各臂合并，
在**合并后的集合**上做与 `qa_trunc.py` 完全相同的句边界截断，回答：
"若长度由代码保证，这个**配置**（而非某一条臂）的成品率是多少？"

口径与 `qa_trunc.py` 逐字一致：`K.split_sents` 切句、顺序累加至再加一句超 `--target`、
重算 `BS.feat`、三档判据不变。另给 Wilson 区间与"占人类上限"。

用法：python -X utf8 code/qa_trunc_pooled.py --target 750 --min 120
"""
from __future__ import annotations

import argparse
import json
import math
import re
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


def strict_of(f) -> bool:
    return Q.len_ok(f) and f["C3"] == 0 and LO <= f["O3c"] <= HI


def clean_of(f) -> bool:
    return Q.len_ok(f) and f["C3"] == 0


def wilson(k: int, n: int, z: float = 1.96):
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return 100 * (c - h) / d, 100 * (c + h) / d


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=750)
    ap.add_argument("--min", type=int, default=120)
    a = ap.parse_args()

    base = ROOT / "results" / "pool_n19"
    groups: dict[tuple, list] = {}
    for d in sorted(base.glob("a_*")):
        if not d.is_dir():
            continue
        meta_p = next(iter(d.glob("*.meta.json")), None)
        meta = {}
        if meta_p:
            try:
                meta = json.loads(meta_p.read_text(encoding="utf-8-sig"))
            except Exception:
                meta = {}
        texts = []
        for f in sorted(d.glob("s*c*.md")):
            if ".skel" in f.name or ".meta" in f.name:
                continue
            texts.append(f.read_text(encoding="utf-8-sig"))
        if len(texts) < a.min:
            continue
        m = re.match(r"s(\d+)c", next(iter(sorted(d.glob("s*c*.md")))).name) if texts else None
        scene = int(m.group(1)) if m else None
        # head 变体（meta 不记 head）按 tag 排除
        if "v1" in d.name or "v2" in d.name:
            continue
        key = (meta.get("fill"), meta.get("skel"), scene)
        groups.setdefault(key, []).extend(texts)

    rows = []
    for (fill, skel, scene), texts in groups.items():
        if len(texts) < a.min:
            continue
        before = [BS.feat(t) for t in texts]
        after = [BS.feat(truncate(t, a.target)) for t in texts]
        n = len(texts)
        s0 = sum(1 for f in before if strict_of(f))
        s1 = sum(1 for f in after if strict_of(f))
        c1 = sum(1 for f in after if clean_of(f))
        lo, hi = wilson(s1, n)
        rows.append(dict(fill=fill or "", skel=skel or "", scene=scene, n=n,
                         strict0=100 * s0 / n, strict1=100 * s1 / n,
                         clean1=100 * c1 / n, lo=lo, hi=hi))

    rows.sort(key=lambda r: -r["strict1"])
    print("人类上限：干净稿 %.1f%%　三档严格 %.1f%%　（截断目标 %d 汉字，同配置合并）\n"
          % (HUMAN_CLEAN, HUMAN_STRICT, a.target))
    print("%-3s %-6s %-6s %5s %9s %9s %-18s %9s %7s"
          % ("场景", "骨架", "配方", "篇数", "截断前", "截断后", "截断后 95%CI", "干净后", "占人类"))
    for r in rows[:16]:
        parts = [p for p in (r["fill"] or "").split(",") if p.strip()]
        dense = "dense" in parts
        base = {"charhook", "nobare", "nb2", "holdobj", "zeroana", "lema3", "seam2", "dense"}
        extras = [p for p in parts if p not in base]
        label = ("E(含dense)" if dense else "去dense") + ("+" + "+".join(extras) if extras else "")
        print("%-3s %-6s %-14s %5d %8.1f%% %8.1f%%  [%5.1f,%5.1f] %8.1f%% %6.0f%%"
              % (r["scene"], r["skel"], label[:14], r["n"], r["strict0"], r["strict1"],
                 r["lo"], r["hi"], r["clean1"], 100 * r["strict1"] / HUMAN_STRICT))
    if rows:
        best = rows[0]
        print("\n合并后最佳：场景%s × %s，截断 %.1f%%（n=%d，CI[%.1f,%.1f]）= 人类的 %.0f%%"
              % (best["scene"], "E(含dense)" if "dense," in best["fill"] else "去dense",
                 best["strict1"], best["n"], best["lo"], best["hi"],
                 100 * best["strict1"] / HUMAN_STRICT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
