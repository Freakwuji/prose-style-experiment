# -*- coding: utf-8 -*-
"""`plans/412`：严格档率的题面带（8 格 = 4 场景 × 2 题）。零额外调用。

用法：python -X utf8 code/qa_strict_q2.py
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS              # noqa: E402
from qa_compare import wilson          # noqa: E402

POOL = ROOT / "results" / "pool_n19"
LO, HI = 39.13, 78.26                  # 人类带 0.7H–1.4H，H=55.9
PAIRS = {
    1: ("a_p12_v2", "a_q2_s1_b", "v2"),
    2: ("a_p17_s2_base", "a_q2_s2_b", "v1"),
    3: ("a_p18_s3_base", "a_q2_s3_b", "v1"),
    4: ("a_p13_s4_base", "a_q2_s4_b", "v1"),
}


def load(tag: str, scene: int):
    out = []
    for f in sorted((POOL / tag).glob("s%dc*.md" % scene)):
        ft = BS.feat(f.read_text(encoding="utf-8-sig"))
        out.append({"len": ft["len"], "C3": ft["C3"], "O3c": ft["O3c"]})
    return out


def tiers(rs):
    lo = sum(1 for r in rs if 600 <= r["len"] <= 900)
    cl = sum(1 for r in rs if 600 <= r["len"] <= 900 and r["C3"] == 0)
    st_ = sum(1 for r in rs if 600 <= r["len"] <= 900 and r["C3"] == 0 and LO <= r["O3c"] <= HI)
    n = len(rs)
    return lo, cl, st_, n, (cl - st_) / cl if cl else float("nan")


def main() -> int:
    print("格         n   长度门    干净稿            严格              干净稿被O3c挡掉")
    cells = {}
    for s, (old, new, head) in PAIRS.items():
        for kind, tag in (("旧", old), ("新", new)):
            rs = load(tag, s)
            lo, cl, st_, n, blocked = tiers(rs)
            w = wilson(st_, n)
            cells[(s, kind, head)] = dict(lo=lo / n, cl=cl / n, st=st_ / n, n=n,
                                          ci=w, blocked=blocked)
            print("s%d%s(%s) %4d  %5.1f%%   %5.1f%%[%.2f,%.2f]  %5.1f%%[%.2f,%.2f]  %.1f%%"
                  % (s, kind, head, n, 100 * lo / n, 100 * cl / n, *wilson(cl, n),
                     100 * st_ / n, w[0] * 100, w[1] * 100, 100 * blocked))

    sts = [100 * v["st"] for v in cells.values()]
    print("\n8 格严格率：min %.1f%% ／ max %.1f%% ／ 极差 %.1fpp" % (min(sts), max(sts), max(sts) - min(sts)))
    q_span = max(abs(100 * (cells[(s, "新", h)]["st"] - cells[(s, "旧", h)]["st"]))
                 for s, (_o, _n, h) in PAIRS.items())
    print("同场景内 新−旧 的最大跨度（题面贡献）：%.1fpp" % q_span)

    def pooled(keys):
        k = 0
        t = 0
        for key in keys:
            v = cells[key]
            k += int(round(v["st"] * v["n"]))
            t += v["n"]
        return k, t, wilson(k, t)

    all_keys = list(cells)
    v1_keys = [k for k in cells if k[2] == "v1"]
    for name, keys in (("全部 8 格", all_keys), ("仅 head v1 的 6 格", v1_keys)):
        k, t, w = pooled(keys)
        print("合并（%s）：%d/%d = %.1f%% CI[%.1f%%, %.1f%%]" % (name, k, t, 100 * k / t, 100 * w[0], 100 * w[1]))

    bl = [100 * v["blocked"] for v in cells.values() if v["blocked"] == v["blocked"]]
    print("\n干净稿被 O3c 挡掉：min %.1f%% ／ max %.1f%% ／ 极差 %.1fpp"
          % (min(bl), max(bl), max(bl) - min(bl)))
    print("J1（极差>10pp）%s ｜ J3（挡掉比例极差>10pp）%s"
          % ("成立" if max(sts) - min(sts) > 10 else "未成立",
             "成立" if max(bl) - min(bl) > 10 else "未成立"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
