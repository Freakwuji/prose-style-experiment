# -*- coding: utf-8 -*-
"""`plans/438`：C3 能不能被配置改掉？（场景内比较，长度合格子集为主口径）零额外调用。

用法：python -X utf8 code/qa_c3_config.py [--min-in 60]
"""
from __future__ import annotations

import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS              # noqa: E402

POOL = ROOT / "results" / "pool_n19"
LO, HI = 39.13, 78.26


def wilson(k, n):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    z = 1.96
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - r) / d, (c + r) / d)


def main() -> int:
    min_in = 60
    if "--min-in" in sys.argv:
        min_in = int(sys.argv[sys.argv.index("--min-in") + 1])

    rows = {}          # scene -> list of (arm, n_all, med, c0_all, n_in, c0_in, strict_in)
    for d in sorted(POOL.glob("a_*")):
        if not d.is_dir():
            continue
        for scene in (1, 2, 3, 4):
            files = sorted(d.glob("s%dc*.md" % scene))
            if not files:
                continue
            docs = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in files]
            n = len(docs)
            med = st.median([x["len"] for x in docs])
            c0_all = sum(1 for x in docs if x["C3"] == 0)
            inb = [x for x in docs if 600 <= x["len"] <= 900]
            n_in = len(inb)
            if n_in == 0:
                continue
            c0_in = sum(1 for x in inb if x["C3"] == 0)
            strict = sum(1 for x in inb if x["C3"] == 0 and LO <= x["O3c"] <= HI)
            rows.setdefault(scene, []).append((d.name, n, med, c0_all, n_in, c0_in, strict))

    print("—— 长度合格子集内的 C3==0 率（主口径，n_in ≥ %d）——" % min_in)
    winners = {}
    for scene in (1, 2, 3, 4):
        lst = [r for r in rows.get(scene, []) if r[4] >= min_in]
        if not lst:
            print("s%d：没有 n_in ≥ %d 的臂" % (scene, min_in))
            continue
        lst.sort(key=lambda r: -r[5] / r[4])
        meds = [r[5] / r[4] for r in lst]
        mid = st.median(meds)
        print("\ns%d：%d 个臂达标，`c0_in` 中位 %.1f%%" % (scene, len(lst), 100 * mid))
        print("  %-26s %5s %5s %7s %8s %9s %7s" % ("臂", "n", "n_in", "中位长", "c0_in", "c0_in95CI", "严格"))
        for arm, n, med, c0a, n_in, c0, stc in lst[:6]:
            lo, hi = wilson(c0, n_in)
            print("  %-26s %5d %5d %7.1f %7.1f%% [%4.1f,%4.1f] %6.1f%%"
                  % (arm, n, n_in, med, 100 * c0 / n_in, 100 * lo, 100 * hi, 100 * stc / n_in))
        winners[scene] = (lst[0], mid)

    print("\n—— 判据 ——")
    ok1 = False
    for scene, (best, mid) in winners.items():
        arm, n, med, c0a, n_in, c0, stc = best
        delta = 100 * (c0 / n_in - mid)
        se = 100 * math.sqrt(max((c0 / n_in) * (1 - c0 / n_in) / n_in + 0.25 / 60, 1e-18))
        if delta >= 2.8 * se:
            ok1 = True
        print("s%d 榜首 %s：c0_in %.1f%% vs 中位 %.1f%% ⇒ Δ %+.1fpp（MDE≈%.1f）"
              % (scene, arm, 100 * c0 / n_in, 100 * mid, delta, 2.8 * se))
    print("J1（存在臂高出同场景中位 ≥MDE）：%s" % ("成立" if ok1 else "**未成立**"))

    rhos = []
    for scene, lst in rows.items():
        big = [r for r in lst if r[4] >= 40]
        if len(big) < 6:
            continue
        x = [r[2] for r in big]
        y = [r[5] / r[4] for r in big]
        rho = spearman(x, y)
        rhos.append(rho)
        print("  s%d：ρ(中位长度, c0_in) = %+.3f（%d 臂）" % (scene, rho, len(big)))
    print("J2（|ρ| < 0.3）：%s" % ("成立" if rhos and all(abs(r) < 0.3 for r in rhos) else "**未成立**"))
    print("\n注：J1 的对照是'同场景其他臂的中位'，不是随机对照；臂间生成日期跨度大，批次漂移混在里面。")
    return 0


def spearman(x, y):
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2 + 1
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r

    rx, ry = ranks(x), ranks(y)
    mx, my = st.mean(rx), st.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den else 0.0


if __name__ == "__main__":
    raise SystemExit(main())
