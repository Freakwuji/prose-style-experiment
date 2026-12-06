# -*- coding: utf-8 -*-
"""用 P8 的 N 阶梯检验「计数要求是否真的抬内容量/句数」（零调用）。

`plans/360` §五 提出"总句数配额"这个杠杆时，只能**类比** P8（"计数窗口会被执行"）。
但 P8 自己的数据就能直接验：若计数要求抬了内容量，**N=0/1/2/∞ 各档的句数与长度应当单调变化**。
本脚本按档汇总 P8 六条臂的 `len` 与句数，并给两两差与 MDE。

注意：P8 的 `fill` 是 `figquota{N}` 系列（比喻配额），不是句数配额 ⇒ **它检验的是
"可数要求 → 内容量"这条链，不是"句数配额 → 长度"本身**。结论只能支持前者。

用法：python -X utf8 code/qa_p8_count.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS  # noqa: E402
import cohesion as K       # noqa: E402


def stats(xs):
    n = len(xs)
    mu = sum(xs) / n
    var = sum((x - mu) ** 2 for x in xs) / (n - 1) if n > 1 else 0.0
    return mu, var, n


def main() -> int:
    base = ROOT / "results" / "pool_n19"
    arms = {}
    for d in sorted(base.glob("a_p8_*")):
        if not d.is_dir():
            continue
        mp = next(iter(d.glob("*.meta.json")), None)
        meta = json.loads(mp.read_text(encoding="utf-8-sig")) if mp else {}
        lns, nss = [], []
        for f in sorted(d.glob("s*c*.md")):
            if ".skel" in f.name or ".meta" in f.name:
                continue
            t = f.read_text(encoding="utf-8-sig")
            lns.append(len(BS.hz(t)))
            nss.append(len(K.split_sents(t)))
        if lns:
            arms[d.name] = dict(fill=meta.get("fill"), n=len(lns), lens=lns, nss=nss)

    if not arms:
        print("没有 P8 臂。")
        return 0

    print("P8 六条臂（`fill` 为 figquotaN 系列，场景 1，骨架 state）\n")
    print("%-16s %-12s %4s %8s %8s %8s %7s"
          % ("tag", "fill", "篇", "均长", "均句数", "每beat句数", "句长"))
    order = ["a_p8_n0_low", "a_p8_n1_low", "a_p8_n2_low", "a_p8_ninf_low",
             "a_p8_n1_high", "a_p8_n2_high"]
    for tag in order:
        if tag not in arms:
            continue
        a = arms[tag]
        mlen, _v, n = stats(a["lens"])
        mns, _v2, _ = stats(a["nss"])
        print("%-16s %-12s %4d %8.1f %8.2f %8.2f %7.2f"
              % (tag, a["fill"], n, mlen, mns, mns / 7, mlen / mns))

    def diff(t1, t2, key):
        if t1 not in arms or t2 not in arms:
            return None
        m1, v1, n1 = stats(arms[t1][key])
        m2, v2, n2 = stats(arms[t2][key])
        d = m1 - m2
        mde = 2.8 * math.sqrt(v1 / n1 + v2 / n2)
        return d, mde, abs(d) / mde if mde else 0.0

    print("\n低冲突档的阶梯差（Δ 与 MDE，z=|Δ|/MDE）：")
    for key, name in (("lens", "均长"), ("nss", "均句数")):
        print("  %s：" % name)
        for t1, t2, lab in (("a_p8_n1_low", "a_p8_n0_low", "N1−N0"),
                            ("a_p8_n2_low", "a_p8_n1_low", "N2−N1"),
                            ("a_p8_ninf_low", "a_p8_n2_low", "N∞−N2")):
            r = diff(t1, t2, key)
            if r:
                print("    %-8s Δ=%+7.2f  MDE=%6.2f  z=%5.2f%s"
                      % (lab, r[0], r[1], r[2], "  ✅超MDE" if r[2] > 1 else "  ❌未超MDE"))

    print("\n判读：若 N 阶梯在句数上**没有**单调差，则 P8 的'计数被执行'只在"
          "**被数的那个类型**上生效，不能推断它会抬总内容量 ⇒ `plans/360` §五 的类比**需降级**。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
