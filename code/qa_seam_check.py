# -*- coding: utf-8 -*-
"""操纵检查：禁顶针指令有没有被模型执行（只读，零调用）。

不引入新指标——直接用规范 `feat` 里的 `C3`（顶针计数，二元化特征：0 或 ≥13）。

读法：
  · 若处理臂 `P(C3==0)` 明显高于对照 且**有顶针的篇都只有零星几个**（均值接近 0）
    ⇒ 指令被执行过，但强度不足；
  · 若处理臂**分布与对照几乎一样**（`P(C3≥1)` 相近、均值相近）
    ⇒ 指令没被执行 ⇒ 判决写"指令未被遵守"，不能写"禁顶针无效"。

用法：python -X utf8 code/qa_seam_check.py 对照臂 处理臂
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_metrics as Q  # noqa: E402


def cols(tag: str) -> list[int]:
    return [f["C3"] for f in Q.load(tag)]


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    a, b = sys.argv[1], sys.argv[2]
    ca, cb = cols(a), cols(b)
    if not ca or not cb:
        print("缺数据：%s=%d  %s=%d" % (a, len(ca), b, len(cb)))
        return 1

    print("%-26s %5s %8s %8s %8s %8s" % ("臂", "n", "P(C3=0)", "P(C3>=1)", "C3均值", "C3中位"))
    for tag, c in ((a, ca), (b, cb)):
        print("%-26s %5d %8.1f %8.1f %8.2f %8.1f"
              % (tag, len(c),
                 100.0 * sum(1 for x in c if x == 0) / len(c),
                 100.0 * sum(1 for x in c if x >= 1) / len(c),
                 st.mean(c), st.median(c)))

    nz_a = [x for x in ca if x >= 1]
    nz_b = [x for x in cb if x >= 1]
    print("\n有顶针的篇里，顶针个数的均值：")
    print("  对照 %s" % ("%.2f (k=%d)" % (st.mean(nz_a), len(nz_a)) if nz_a else "无"))
    print("  处理 %s" % ("%.2f (k=%d)" % (st.mean(nz_b), len(nz_b)) if nz_b else "无"))

    d = 100.0 * (sum(1 for x in cb if x == 0) / len(cb) - sum(1 for x in ca if x == 0) / len(ca))
    print("\nΔP(C3==0)（处理−对照）= %+.1fpp" % d)
    if abs(d) < 5.0:
        print("⇒ **两臂分布几乎一致：指令很可能未被遵守**（判决须写\"指令未被遵守\"，不是\"禁顶针无效\"）")
    elif d > 0:
        print("⇒ 处理臂顶针更少：指令被执行，效应见主判决")
    else:
        print("⇒ 处理臂顶针反而更多：指令被执行但起了反作用")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
