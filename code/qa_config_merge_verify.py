# -*- coding: utf-8 -*-
"""配置合并最高（长度门/干净稿/严格）能否复算出来？（`plans/372` 预注册的执行脚本，零调用）

分组键 = (scene_file, fill 精确字符串)，臂 rows 逐篇合并；混合场景臂（scene_file 为 list）排除。
判据（写死）：三项合并率与期望差 ≤0.5pp 且臂数/n 完全一致 ⇒ PASS。

用法：python -X utf8 code/qa_config_merge_verify.py   —— 全 PASS 退出 0
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

LO, HI = 39.13, 78.26


def wilson(k, n, z=1.96):
    if not n:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (100 * (c - h) / d, 100 * (c + h) / d)


def counts(rows, F):
    g = c = s = 0
    for r in rows:
        d = dict(zip(F, r))
        gg = 600 <= d["len"] <= 900
        cc = gg and d["C3"] == 0
        ss = cc and LO <= d["O3c"] <= HI
        g += gg
        c += cc
        s += ss
    return g, c, s


def main() -> int:
    j = json.loads((ROOT / "results" / "qa_arm_features.json").read_text(encoding="utf-8"))
    F, A = j["fields"], j["arms"]

    grp, arms_in = {}, {}
    for t, v in A.items():
        m = v["meta"]
        sc, fl = m.get("scene_file"), m.get("fill")
        if not isinstance(sc, int) or not isinstance(fl, str):
            continue
        grp.setdefault((sc, fl), []).extend(v["rows"])
        arms_in.setdefault((sc, fl), []).append((t, v["rows"]))

    rows = []
    for k, rr in grp.items():
        g, c, s = counts(rr, F)
        n = len(rr)
        rows.append(dict(sc=k[0], fill=k[1], n=n, n_arms=len(arms_in[k]),
                         gate=100 * g / n, clean=100 * c / n, strict=100 * s / n,
                         k_gate=g, k_clean=c, k_strict=s))

    checks = []

    merged = [r for r in rows if r["n_arms"] >= 2]   # 只在有天然重复的配置里取最大

    def report(ep, want, want_arms, want_n):
        top = max(merged, key=lambda r: r[ep])
        lo, hi = wilson(top["k_" + ep], top["n"])
        ok = abs(top[ep] - want) <= 0.5 and top["n_arms"] == want_arms and top["n"] == want_n
        checks.append(ok)
        print("=== %s 最高配置 ===" % ep)
        print("  场景%d  %s" % (top["sc"], top["fill"]))
        print("  合并 %d 臂 / n=%d ⇒ %.2f%%  Wilson95%%CI[%.1f, %.1f]"
              % (top["n_arms"], top["n"], top[ep], lo, hi))
        print("  期望 %.1f%%, %d 臂, n=%d  ⇒ %s" % (want, want_arms, want_n, "PASS" if ok else "FAIL"))
        print("  ⇒ 本次导出口径实得：%.2f%%，%d 臂，n=%d" % (top[ep], top["n_arms"], top["n"]))
        # 单臂最大值是否在合并 CI 之外
        single = [(t, 100 * counts(rr, F)[0 if ep == "gate" else (1 if ep == "clean" else 2)] / len(rr), len(rr))
                  for t, rr in arms_in[(top["sc"], top["fill"])]]
        smax = max(single, key=lambda x: x[1])
        outside = not (lo <= smax[1] <= hi)
        print("  单臂最高 %s = %.1f%%（n=%d）%s合并 CI，差 %+.1f pp"
              % (smax[0], smax[1], smax[2], "在" if not outside else "**在**", smax[1] - top[ep]))
        print()
        return top

    tg = report("gate", 63.1, 3, 360)
    tc = report("clean", 38.5, 8, 960)
    ts = report("strict", 22.6, 6, 558)

    print("=== 各端点合并率前 3（描述性，不比排名）===")
    for ep in ("gate", "clean", "strict"):
        top3 = sorted(merged, key=lambda r: -r[ep])[:3]
        print("%-7s %s" % (ep, "  |  ".join("s%d %s %.1f%%(n=%d,%d臂)"
                                            % (r["sc"], r["fill"][:24], r[ep], r["n"], r["n_arms"])
                                            for r in top3)))

    print("\n%s（%d 项）" % ("全部 PASS" if all(checks) else "存在 FAIL", len(checks)))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
