# -*- coding: utf-8 -*-
"""控制句长后 `edge_cv` 是否仍有区分力（`plans/385`，零调用）。

1) 最近邻 1:1 匹配（篇均句长）后算配对胜率；
2) 三分位分层 AUC。

用法：python -X utf8 code/qa_p3_lenmatch.py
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
import qa_p3_cvgate as G         # noqa: E402

SEPS = "，、；：,;:"


def doc_stats(t):
    ss = K.split_sents(t)
    lens = [len(K.hz(s)) for s in ss]
    mean_sent = st.mean(lens) if lens else 0.0
    return mean_sent, G.edge_cv(t, SEPS)


def main() -> int:
    hum = [doc_stats(t) for t in BPS.human_anchors(40)]
    d = ROOT / "results" / "pool_n19" / "a_p12_v2"
    fs = [f for f in sorted(d.glob("s1c*.md")) if ".skel" not in f.name and ".meta" not in f.name][:200]
    mach = [doc_stats(f.read_text(encoding="utf-8-sig")) for f in fs]
    print("人类 %d / 机器 %d" % (len(hum), len(mach)))
    print("篇均句长：人类 均%.2f 范围[%.1f,%.1f] | 机器 均%.2f 范围[%.1f,%.1f]"
          % (st.mean([x[0] for x in hum]), min(x[0] for x in hum), max(x[0] for x in hum),
             st.mean([x[0] for x in mach]), min(x[0] for x in mach), max(x[0] for x in mach)))

    # 1:1 最近邻匹配（不放回，按人类篇顺序贪心）
    pool = list(mach)
    pairs = []
    for hm, hc in sorted(hum, key=lambda x: x[0]):
        if not pool:
            break
        best = min(pool, key=lambda m: abs(m[0] - hm))
        pool.remove(best)
        pairs.append((hm, hc, best[0], best[1]))
    win = sum(1 for hm, hc, mm, mc in pairs if hc > mc)
    tie = sum(1 for hm, hc, mm, mc in pairs if hc == mc)
    n = len(pairs)
    rate = (win + 0.5 * tie) / n
    dmean = st.mean([abs(a - b) for a, _, b, _ in pairs])
    print("\n=== J1 最近邻匹配 ===")
    print("  对 %d 对；胜 %d 平 %d ⇒ 配对胜率 %.3f" % (n, win, tie, rate))
    print("  匹配后篇均句长差：均 %.2f 字 / 中位 %.2f" % (dmean, st.median([abs(a - b) for a, _, b, _ in pairs])))
    print("  匹配后 edge_cv：人 %.3f / 机 %.3f" % (st.mean([x[1] for x in pairs]), st.mean([x[3] for x in pairs])))
    j1 = "控制句长后仍强区分" if rate >= 0.90 else ("区分力主要来自句长" if rate <= 0.70 else "未能证明")
    print("  J1：%s（阈值 0.90 / 0.70）" % j1)
    print("  J3：句长差 %s" % ("≈0 匹配成功" if dmean <= 2.0 else ">2 字、匹配失败、J1 作废"))

    # 三分位分层
    alla = sorted([(x[0], 1, x[1]) for x in hum] + [(x[0], 0, x[1]) for x in mach])
    n_all = len(alla)
    print("\n=== J2 三分位分层 AUC ===")
    tot, wsum, acc = 0, 0, 0.0
    for q in (0, 1, 2):
        lo = int(n_all * q / 3)
        hi = int(n_all * (q + 1) / 3)
        chunk = alla[lo:hi]
        h = [v for _, lab, v in chunk if lab == 1]
        m = [v for _, lab, v in chunk if lab == 0]
        if len(h) < 4 or len(m) < 4:
            print("  箱%d 跳过（人%d 机%d）" % (q + 1, len(h), len(m)))
            continue
        a, raw, ci = G.sym_auc_ci(m, h)
        w = len(chunk)
        tot += w
        wsum += w
        acc += w * a
        print("  箱%d 句长[%.1f,%.1f] 人%d 机%d 对称AUC %.3f" %
              (q + 1, chunk[0][0], chunk[-1][0], len(h), len(m), a))
    if tot:
        merged = acc / wsum
        print("  加权合并 %.3f（全样本 K1 = 0.983）⇒ 差 %.3f %s" %
              (merged, 0.983 - merged, "⇒ 依赖句长" if abs(0.983 - merged) > 0.15 else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
