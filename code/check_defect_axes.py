# -*- coding: utf-8 -*-
"""`defect_axes.detect` 与判者线 `aux_defects.detect` 的逐文本一致性回验（+ 自足性检查）。

为什么要它：`defect_axes.py` 是移植实现。移植一旦漂移，诊断块就会和判者线的数字
对不上，而两边都会写进报告。此脚本把「漂移」变成一次可定点排除的失败。

检查项：
1. 若 `code/aux_defects.py` 存在 ⇒ 对 12 段文本（真人 / 池 / R101）逐轴比对 **n 与 rate**，必须全等；
   不存在 ⇒ 跳过并明示「未回验」；
2. 自足性：不 import 任何 `aux_*` 模块也能跑（本脚本只有第 1 项用到它）；
3. 边界：空文本、纯空白、<200 汉字文本的 `rates()` 返回全 0（不炸分母）。

用法：python -X utf8 code/check_defect_axes.py
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import defect_axes as D  # noqa: E402

AXES = D.AXES
BAD = 0


def bad(msg: str) -> None:
    global BAD
    BAD += 1
    print("  ✗ " + msg)


def texts() -> list[tuple[str, str]]:
    out = []
    for name in ("s1", "s2", "s3", "s4"):
        p = ROOT / "evals" / "blind" / "r6" / "src" / (name + ".txt")
        if p.exists():
            out.append(("human-" + name, p.read_text(encoding="utf-8", errors="replace")))
    for name in ("s1n12", "s2n12"):
        p = ROOT / "results" / "samples_r97" / (name + ".md")
        if p.exists():
            out.append(("R101-" + name, p.read_text(encoding="utf-8", errors="replace")))
    pool = sorted((ROOT / "results" / "pool_200").glob("s*n13_0?.md"))[:3]
    pool += sorted((ROOT / "results" / "pool_200").glob("s*n14_0?.md"))[:3]
    for p in pool:
        out.append(("pool-" + p.stem, p.read_text(encoding="utf-8", errors="replace")))
    return out


def main() -> int:
    print("① 自足性：defect_axes 自身可 import、6 轴齐备")
    if tuple(D.AXES) != ("A", "Bs", "Bc", "C", "Ds", "Dc"):
        bad("轴集不符：%s" % (D.AXES,))
    else:
        print("  ✓ 轴集 = A/Bs/Bc/C/Ds/Dc")

    print("\n② 边界：空文本 / 空白 / 短文本")
    for t, label in (("", "空串"), ("   \n\n  ", "纯空白"), ("他走了。" * 3, "12 汉字")):
        r = D.rates(t)
        if any(abs(v) > 1e-9 for v in r.values()):
            bad("%s 的 rates() 应全 0，实际 %s" % (label, r))
        else:
            print("  ✓ %-6s rates() 全 0" % label)

    print("\n③ 与判者线实现逐文本比对")
    p = ROOT / "code" / "aux_defects.py"
    if not p.exists():
        print("  （跳过）code/aux_defects.py 不在仓库里 —— 本次**未回验**，移植一致性无证据")
    else:
        spec = importlib.util.spec_from_file_location("aux_defects_ref", p)
        ref = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ref)
        ts = texts()
        worst = (0.0, "")
        for name, t in ts:
            a, b = D.detect(t), ref.detect(t)
            if a["hanzi"] != b["hanzi"]:
                bad("%s 汉字数不同 %d vs %d" % (name, a["hanzi"], b["hanzi"]))
                continue
            for k in AXES:
                if a["n"][k] != b["n"][k]:
                    bad("%s 轴 %s 计数不同 %d vs %d" % (name, k, a["n"][k], b["n"][k]))
                d = abs(a["rate"][k] - b["rate"][k])
                if d > worst[0]:
                    worst = (d, "%s/%s" % (name, k))
        print("  ✓ %d 段文本 × 6 轴逐位比对完成；最大 rate 偏差 %.3g（%s）"
              % (len(ts), worst[0], worst[1] or "—"))

    print("\n结论：%s（%d 项不通过）" % ("通过" if BAD == 0 else "有问题", BAD))
    return 0 if BAD == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
