# -*- coding: utf-8 -*-
"""`plans/508`：补写臂的**配对**评估（源稿 vs 补写稿，同一篇一一对应）。

为什么不能用两独立比例公式：`plans/507` 的补写臂是同一批 300 篇的改写，
两边高度相关（`A87` 的 `Δln` 恒等式仍成立，但 z 检验必须按配对算）。

输出：
  · 两臂的边缘率（中位/偏短/偏长/`C3`/干净稿/严格率/内带率）；
  · **配对转移表**（源严格 × 补写严格），以及 b/c 与二项检验的精确 p；
  · `Δln` 恒等式复核；
  · 半批（前 150 / 后 150）的严格率差。

用法：
  python -X utf8 code/qa_rew_arm_eval.py --src a_win700_s2_h --dst a_win700_s2_h_rew --scene s2
"""
from __future__ import annotations

import math
import statistics as st
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import band_twoside as BS      # noqa: E402

LO, HI = 39.13, 78.26
POOL = ROOT / "results" / "pool_n19"


def feats(p: Path):
    return BS.feat(p.read_text(encoding="utf-8-sig"))


def rates(rows):
    n = len(rows)
    lens = [x["len"] for x in rows]
    clean = [x for x in rows if 600 <= x["len"] <= 900 and x["C3"] == 0]
    strict = [x for x in clean if LO <= x["O3c"] <= HI]
    return dict(
        n=n, med=st.median(lens),
        short=sum(1 for x in rows if x["len"] < 600) / n,
        long=sum(1 for x in rows if x["len"] > 900) / n,
        c3=sum(1 for x in rows if x["C3"] != 0) / n,
        clean=len(clean) / n, strict=len(strict) / n,
        inner=(len(strict) / len(clean)) if clean else 0.0,
    )


def show(tag, r):
    print("%-22s n=%3d 中位%6.1f 偏短%5.1f%% 偏长%5.1f%% C3%5.1f%% 干净稿%5.1f%% 严格率%5.1f%% 内带%5.1f%%"
          % (tag, r["n"], r["med"], 100 * r["short"], 100 * r["long"], 100 * r["c3"],
             100 * r["clean"], 100 * r["strict"], 100 * r["inner"]))


def binom_two_sided(b: int, c: int) -> float:
    """精确二项检验（H0: b=c），b+c 小时直接求和。"""
    m = b + c
    if m == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(m, i) for i in range(0, k + 1)) / (2 ** m)
    return min(1.0, 2 * tail)


def main() -> int:
    argv = sys.argv[1:]

    def opt(n, d):
        return argv[argv.index(n) + 1] if n in argv else d

    src_tag = opt("--src", "a_win700_s2_h")
    dst_tag = opt("--dst", "a_win700_s2_h_rew")
    scene = opt("--scene", "s2")

    src_dir, dst_dir = POOL / src_tag, POOL / dst_tag
    def _numkey(nm):
        mm = re.match(r"s(\d+)c(\d+)\.md", nm)
        return (int(mm.group(1)), int(mm.group(2))) if mm else (99, 0)

    # 半批切分必须按数值序（字典序会把 s4c100 排在 s4c11 之前 ⇒ 2026-12-13 修正）
    names = sorted((p.name for p in dst_dir.glob("%sc*.md" % scene)), key=_numkey)
    if not names:
        raise SystemExit("!! 目的 tag 里没有 %s 的稿子" % scene)

    rows_s, rows_d, pairs = [], [], []
    for nm in names:
        sp = src_dir / nm
        if not sp.exists():
            continue
        fs, fd = feats(sp), feats(dst_dir / nm)
        rows_s.append(fs)
        rows_d.append(fd)
        ps = 600 <= fs["len"] <= 900 and fs["C3"] == 0 and LO <= fs["O3c"] <= HI
        pd = 600 <= fd["len"] <= 900 and fd["C3"] == 0 and LO <= fd["O3c"] <= HI
        pairs.append((ps, pd))

    A, B = rates(rows_s), rates(rows_d)
    print("== 源 vs 补写（配对 n=%d）==" % len(pairs))
    show("源 " + src_tag, A)
    show("补写 " + dst_tag, B)
    print()
    print("中位变化：%.1f → %.1f（%+.1f 字）" % (A["med"], B["med"], B["med"] - A["med"]))

    b = sum(1 for ps, pd in pairs if (not ps) and pd)      # 变好
    c = sum(1 for ps, pd in pairs if ps and (not pd))      # 变坏
    keep_good = sum(1 for ps, pd in pairs if ps and pd)
    keep_bad = sum(1 for ps, pd in pairs if (not ps) and (not pd))
    print()
    print("== 配对转移表（严格率）==")
    print("  源严格→补写严格 %3d   源严格→补写不严 %3d" % (keep_good, c))
    print("  源不严→补写严格 %3d   源不严→补写不严 %3d" % (b, keep_bad))
    p = binom_two_sided(b, c)
    print("  b=%d（变好） c=%d（变坏） 精确二项 p=%.4f" % (b, c, p))
    d = B["strict"] - A["strict"]
    se = math.sqrt(max(0.0, (b + c) - (b - c) ** 2 / len(pairs))) / len(pairs) if pairs else float("nan")
    print("  Δ= %+.1fpp  配对标准误 %.2fpp  z≈%+.2f" % (100 * d, 100 * se, d / se if se else float("nan")))

    print()
    l1 = math.log(B["clean"] / A["clean"]) if A["clean"] and B["clean"] else float("nan")
    l2 = math.log(B["inner"] / A["inner"]) if A["inner"] and B["inner"] else float("nan")
    l3 = math.log(B["strict"] / A["strict"]) if A["strict"] and B["strict"] else float("nan")
    print("== A87 恒等式 ==  Δln干净%+.3f + Δln内带%+.3f = %+.3f，实测 Δln严格%+.3f" % (l1, l2, l1 + l2, l3))

    half = len(pairs) // 2
    s1 = sum(1 for _, pd in pairs[:half] if pd) / max(1, half)
    s2 = sum(1 for _, pd in pairs[half:] if pd) / max(1, len(pairs) - half)
    print("== 半批 ==  前%d: %.1f%%  后%d: %.1f%%  差 %.1fpp"
          % (half, 100 * s1, len(pairs) - half, 100 * s2, 100 * abs(s1 - s2)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
