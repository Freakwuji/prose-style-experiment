# -*- coding: utf-8 -*-
"""`plans/520`：**0 成本**检验"删减为什么打崩 `O3c`"。

`O3c`（`code/cohesion.py:114`）= 相邻句"实字集合"Jaccard 的**平均**（×1000）。
⇒ 它是**尺度无关**的量（句子越少不影响均值本身），
   但**删句会造出新的邻接对**（原本隔着两句的现在贴在一起），新邻接对的实字重合通常更低
   ⇒ 均值被拉低。本脚本检验三件事：

  1. 配对（300 篇）：`ΔO3c` 与"删掉的比例"是否同向、多强；
  2. 全库（n≥100 的臂）：臂中位长度与臂中位 `O3c` 是否相关（长度是不是 `O3c` 的混杂）；
  3. 库内：单篇长度与 `O3c` 的相关系数（pooled）。

用法：
  python -X utf8 code/qa_o3c_len.py
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import band_twoside as BS      # noqa: E402
import cohesion as CO          # noqa: E402

POOL = ROOT / "results" / "pool_n19"
LO, HI = 39.13, 78.26


def pear(xs, ys):
    n = len(xs)
    if n < 3:
        return float("nan")
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sx = sum((x - mx) ** 2 for x in xs) ** 0.5
    sy = sum((y - my) ** 2 for y in ys) ** 0.5
    return sxy / (sx * sy) if sx and sy else float("nan")


def pair_analysis(src_tag, dst_tag, pat):
    src, dst = POOL / src_tag, POOL / dst_tag
    d_len, d_o3c, keep = [], [], []
    o_s, o_d = [], []
    for f in sorted(dst.glob(pat)):
        g = src / f.name
        if not g.exists():
            continue
        ts = g.read_text(encoding="utf-8-sig")
        td = f.read_text(encoding="utf-8-sig")
        fs, fd = BS.feat(ts), BS.feat(td)
        d_len.append(fd["len"] - fs["len"])
        d_o3c.append(fd["O3c"] - fs["O3c"])
        o_s.append(fs["O3c"])
        o_d.append(fd["O3c"])
        keep.append(fd["len"] / fs["len"] if fs["len"] else float("nan"))
    print("== 配对 %s → %s（n=%d）==" % (src_tag, dst_tag, len(d_len)))
    print("  Δlen 中位 %+.1f   ΔO3c 中位 %+.1f   r(Δlen,ΔO3c)=%+.3f"
          % (st.median(d_len), st.median(d_o3c), pear(d_len, d_o3c)))
    print("  输出/源 长度比 中位 %.3f" % st.median(keep))
    n = len(o_s)
    low_s = sum(1 for x in o_s if x < LO) / n
    in_s = sum(1 for x in o_s if LO <= x <= HI) / n
    hi_s = sum(1 for x in o_s if x > HI) / n
    low_d = sum(1 for x in o_d if x < LO) / n
    in_d = sum(1 for x in o_d if LO <= x <= HI) / n
    hi_d = sum(1 for x in o_d if x > HI) / n
    print("  O3c 中位 %.1f → %.1f" % (st.median(o_s), st.median(o_d)))
    print("  低于带 %.1f%%→%.1f%%   带内 %.1f%%→%.1f%%   高于带 %.1f%%→%.1f%%"
          % (100 * low_s, 100 * low_d, 100 * in_s, 100 * in_d, 100 * hi_s, 100 * hi_d))
    return d_len, d_o3c


def main() -> int:
    pair_analysis("a_c3list_s1_rew", "a_trim_s1", "s1c*.md")
    print()
    pair_analysis("a_win700_s2_h", "a_win700_s2_h_rew", "s2c*.md")
    print()
    pair_analysis("a_sk_conn1h_s1_4800", "a_sk_s1_4800_rew", "s1c*.md")
    print()

    print("== 全库：臂中位长度 vs 臂中位 O3c（n≥100 的臂）==")
    rows = []
    for d in sorted(POOL.glob("a_*")):
        fs = [f for f in d.glob("s*c*.md")]
        if len(fs) < 100:
            continue
        feats = []
        for f in fs:
            try:
                feats.append(BS.feat(f.read_text(encoding="utf-8-sig")))
            except Exception:                       # noqa: BLE001
                pass
        if not feats:
            continue
        rows.append((d.name, len(feats), st.median(x["len"] for x in feats),
                     st.median(x["O3c"] for x in feats),
                     sum(1 for x in feats if LO <= x["O3c"] <= HI) / len(feats)))
    rows.sort(key=lambda r: r[2])
    for nm, n, ml, mo, inb in rows:
        print("  %-26s n=%3d 中位长%6.1f 中位O3c%5.1f 内带%5.1f%%" % (nm, n, ml, mo, 100 * inb))
    print()
    print("  跨臂 r(中位长, 中位O3c) = %+.3f   跨臂 r(中位长, 内带率) = %+.3f"
          % (pear([r[2] for r in rows], [r[3] for r in rows]),
             pear([r[2] for r in rows], [r[4] for r in rows])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
