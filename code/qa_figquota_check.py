# -*- coding: utf-8 -*-
"""P8「最多 N 处比喻」是否被执行？（`plans/362` 预注册的执行脚本，零调用）

量：`defect_axes.detect(t)["n"]["C"]` = 比喻处数（绝对条数）。
判据（写死在 `plans/362` §三）：
  N=0 被执行 ⟺ 条数=0 的比例 ≥80%
  N=1 被执行 ⟺ 条数≤1 的比例 ≥80%
  N=2 被执行 ⟺ 条数≤2 的比例 ≥80%
  机制：N=0 未被执行 ⇒ 不数数；N=0 被执行但 N≥1 未被执行 ⇒ 冲突；三档全过 ⇒ 指令有效。

用法：python -X utf8 code/qa_figquota_check.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import defect_axes as D  # noqa: E402

SPEC = {"a_p8_n0_low": 0, "a_p8_n1_low": 1, "a_p8_n2_low": 2, "a_p8_ninf_low": None,
        "a_p8_n1_high": 1, "a_p8_n2_high": 2}
LOW = ["a_p8_n0_low", "a_p8_n1_low", "a_p8_n2_low", "a_p8_ninf_low"]
HIGH = ["a_p8_n1_high", "a_p8_n2_high"]


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def arm_counts(tag):
    d = ROOT / "results" / "pool_n19" / tag
    if not d.is_dir():
        return None
    out = []
    for f in sorted(d.glob("s*c*.md")):
        if ".skel" in f.name or ".meta" in f.name:
            continue
        t = f.read_text(encoding="utf-8-sig")
        r = D.detect(t)
        out.append(r["n"]["C"])
    return out


def report(tags, title):
    print("\n=== %s ===" % title)
    print("%-16s %-4s %4s %8s %10s %12s %-22s %s"
          % ("tag", "N", "篇", "均条数", "条数=0", "条数≤N", "≤N 的 95%CI", "判定"))
    verdicts = {}
    for tag in tags:
        cs = arm_counts(tag)
        if not cs:
            continue
        n = len(cs)
        cap = SPEC[tag]
        zero = sum(1 for c in cs if c == 0)
        if cap is None:
            le = None
            ci = (0.0, 0.0)
            verdict = "无上限（对照）"
        else:
            le = sum(1 for c in cs if c <= cap)
            ci = wilson(le, n)
            ok = le / n >= 0.80
            verdict = "✅ 被执行" if ok else "❌ 未被执行"
            verdicts[tag] = ok
        print("%-16s %-4s %4d %8.2f %5d(%3.0f%%) %4s %-22s %s"
              % (tag, "∞" if cap is None else cap, n, sum(cs) / n,
                 zero, 100.0 * zero / n,
                 "—" if le is None else "%d(%3.0f%%)" % (le, 100.0 * le / n),
                 "—" if cap is None else "[%.0f%%,%.0f%%]" % (100 * ci[0], 100 * ci[1]),
                 verdict))
    return verdicts


def main() -> int:
    vl = report(LOW, "主判定：低冲突四臂（同骨架 state、无 E 配方混杂）")
    report(HIGH, "参考：高冲突两臂（含 E 配方，不可与上面直接比）")

    print("\n--- 机制判据（`plans/362` §三）---")
    n0 = vl.get("a_p8_n0_low")
    n1 = vl.get("a_p8_n1_low")
    n2 = vl.get("a_p8_n2_low")
    if n0 is None:
        print("缺 N=0 臂，无法判定。")
        return 0
    if not n0:
        print("判决：**不数数** —— 连「一处都不写」都没做到（N=0 服从率 <80%）。")
    elif n1 is False or n2 is False:
        bad = [t for t, ok in (("N=1", n1), ("N=2", n2)) if ok is False]
        print("判决：**冲突** —— 模型能禁（N=0 被执行），但 %s 未被执行"
              "（写到 ≥1 处就不肯停，风格需要比喻）。" % "、".join(bad))
    else:
        print("判决：**指令有效** —— 三档全部被执行（与我的预期相反，须写进结果）。")

    print("\n⚠️ 功效：每臂 n=40 ⇒ 比例 MDE≈31pp、Wilson 半宽≈±15pp；"
          "服从率落在 65–95%% 时只能写「方向与预期一致/不一致」，不能写「证明」（§五）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
