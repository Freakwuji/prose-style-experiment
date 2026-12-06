# -*- coding: utf-8 -*-
"""`edge_cv` 对分句口径的稳健性（`plans/384`，零调用）。

K1 = 现行（，、；：,;:） K2 = 窄（，、,） K3 = 句级（。！？…）

用法：python -X utf8 code/qa_p3_cvgate.py
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import build_pool_specs as BPS   # noqa: E402
import cohesion as K             # noqa: E402

SEPS = {"K1_现行": "，、；：,;:", "K2_窄": "，、,", "K3_句级": "。！？…"}


def edge_cv(t, seps):
    ss = K.split_sents(t)
    lens = []
    for s in ss:
        cur = ""
        for ch in s:
            cur += ch
            if ch in seps:
                if len(K.hz(cur)) > 0:
                    lens.append(len(K.hz(cur)))
                cur = ""
        if len(K.hz(cur)) > 0:
            lens.append(len(K.hz(cur)))
    lens = [x for x in lens if x > 0]
    if len(lens) < 3:
        return 0.0
    m = st.mean(lens)
    return st.stdev(lens) / m if m else 0.0


def sym_auc_ci(x, y):
    n1, n2 = len(x), len(y)
    allv = sorted([(v, 0) for v in x] + [(v, 1) for v in y])
    ranks = [0.0] * len(allv)
    i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        r = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[k] = r
        i = j + 1
    r1 = sum(r for r, (_, lab) in zip(ranks, allv) if lab == 0)
    a = (r1 - n1 * (n1 + 1) / 2.0) / (n1 * n2)
    import math
    q1 = a / (2 - a)
    q2 = 2 * a * a / (1 + a)
    se = math.sqrt((a * (1 - a) + (n1 - 1) * (q1 - a * a) + (n2 - 1) * (q2 - a * a)) / (n1 * n2))
    return max(a, 1 - a), a, (a - 1.96 * se, a + 1.96 * se)


def main() -> int:
    hum_t = BPS.human_anchors(40)
    d = ROOT / "results" / "pool_n19" / "a_p12_v2"
    fs = [f for f in sorted(d.glob("s1c*.md")) if ".skel" not in f.name and ".meta" not in f.name][:200]
    mach_t = [f.read_text(encoding="utf-8-sig") for f in fs]
    print("人类 %d 条 / 机器 %d 篇" % (len(hum_t), len(mach_t)))

    res = {}
    for name, seps in SEPS.items():
        h = [edge_cv(t, seps) for t in hum_t]
        m = [edge_cv(t, seps) for t in mach_t]
        s, raw, ci = sym_auc_ci(m, h)
        res[name] = (s, st.mean(h), st.mean(m))
        print("%-10s 人类 均%.3f 中%.3f | 机器 均%.3f 中%.3f | 对称AUC %.3f（原始 %.3f）CI[%.2f,%.2f]"
              % (name, st.mean(h), st.median(h), st.mean(m), st.median(m), s, raw, *ci))

    all_hi = all(res[n][0] >= 0.95 for n in res)
    same_dir = all(res[n][1] > res[n][2] for n in res)
    print("\nJ1：三套口径全 ≥0.95 ⇒ %s（最低 %.3f @ %s）"
          % ("稳健" if all_hi else "不稳健", min(r[0] for r in res.values()),
             min(res, key=lambda n: res[n][0])))
    print("J2：三套都人高于机 ⇒ %s" % ("同向" if same_dir else "方向不一致"))
    if not all_hi:
        print("J3：存在 <0.95 的口径 ⇒ 若 <0.90 则 381 的 0.984 降级为「K1 口径下的读数」")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
