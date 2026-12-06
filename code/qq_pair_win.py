"""多窗口配对检验工具（`plans/325 §八` 纪律的机械化）。

用法：
    python -u -X utf8 code/qq_pair_win.py <窗口名> <lean臂tag> <long臂tag> [--save]
自动：
  1) 两臂 `|d|` 与族内 SD 参考；
  2) 配对双层 bootstrap 的 Δ 与其 95% 区间；
  3) **对照零假设分布**（`results/qq_timeline.json` 的 81 步）报分位与经验 p；
  4) 把本窗口结果追加到 `results/qq_windows.json`，并给出**跨窗口合并**的符号检验 p。
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from qq_feat_cache import feats_tag  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
TIMELINE = ROOT / "results" / "qq_timeline.json"
WINDOWS = ROOT / "results" / "qq_windows.json"
REPS = 60
N_M = 200
AXES_N = 7


def null_dist() -> np.ndarray:
    d = json.loads(TIMELINE.read_text(encoding="utf-8"))
    steps = []
    for v in d["families"].values():
        for a, b in zip(v, v[1:]):
            steps.append(abs(b["l2"] - a["l2"]))
    return np.array(steps)


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    name, tag_a, tag_b = argv[0], argv[1], argv[2]
    save = "--save" in argv
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    works = [np.array(v, float) for v in byw.values()]
    nw = len(works)
    mats = {"A": feats_tag(tag_a), "B": feats_tag(tag_b)}
    for k, t in (("A", tag_a), ("B", tag_b)):
        if len(mats[k]) == 0:
            print("⚠ %s(%s) 无特征" % (k, t))
            return 1
    rng = np.random.default_rng(abs(hash(name)) % (2**31))
    vals = {"A": [], "B": []}
    for _ in range(REPS):
        H = np.vstack([works[i] for i in rng.integers(0, nw, nw)])
        mu, sd = H.mean(0), H.std(0, ddof=1)
        for k, M in mats.items():
            Mb = M[rng.integers(0, len(M), N_M)]
            vals[k].append(float(np.linalg.norm((Mb.mean(0) - mu) / sd)))
    a, b = np.array(vals["A"]), np.array(vals["B"])
    dv = b - a
    lo, hi = np.percentile(dv, [2.5, 97.5])
    print("窗口 %s" % name)
    print("  %-18s |d|=%.3f SD=%.3f 95%%[%.3f,%.3f]" % (tag_a, a.mean(), a.std(ddof=1), *np.percentile(a, [2.5, 97.5])))
    print("  %-18s |d|=%.3f SD=%.3f 95%%[%.3f,%.3f]" % (tag_b, b.mean(), b.std(ddof=1), *np.percentile(b, [2.5, 97.5])))
    print("  Δ(B−A) = %+.3f  SD=%.3f 95%%[%+.3f,%+.3f]  P(Δ<0)=%.2f"
          % (dv.mean(), dv.std(ddof=1), lo, hi, float((dv < 0).mean())))
    nd = null_dist()
    ad = abs(float(dv.mean()))
    pct = float((nd < ad).mean())
    p_emp = float(min(1.0, 2 * min((nd > ad).mean(), (nd < ad).mean())))
    print("  零假设对照：|Δ|=%.3f 位于零分布 %.0f 分位，经验双侧 p≈%.2f" % (ad, 100 * pct, p_emp))
    if ad < 0.13:
        s = "**无信息**（低于安静窗口 MDE）"
    elif ad < 0.30:
        s = "**中等偏弱**（不到整夜 MDE 0.30）"
    elif ad < 0.40:
        s = "**中等**（过整夜 MDE）"
    else:
        s = "**强**（>0.40，超出零分布 p95）"
    print("  幅度读法：%s" % s)
    rec = {"window": name, "A": tag_a, "B": tag_b,
           "l2_A": float(a.mean()), "l2_B": float(b.mean()),
           "delta": float(dv.mean()), "ci": [float(lo), float(hi)],
           "null_pct": pct, "p_emp": p_emp}
    if save:
        log = json.loads(WINDOWS.read_text(encoding="utf-8")) if WINDOWS.exists() else {"pairs": []}
        log["pairs"] = [p for p in log["pairs"] if p["window"] != name] + [rec]
        WINDOWS.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
        print("  已记入 %s（当前 %d 个窗口）" % (WINDOWS.name, len(log["pairs"])))
    # 跨窗口符号检验
    log = json.loads(WINDOWS.read_text(encoding="utf-8")) if WINDOWS.exists() else {"pairs": []}
    ps = [p for p in log["pairs"] if p["window"] != name] + ([rec] if save else [])
    if len(ps) >= 2:
        neg = sum(1 for p in ps if p["delta"] < 0)
        n = len(ps)
        # 单侧二项（负方向）
        from math import comb
        p_one = sum(comb(n, k) for k in range(neg, n + 1)) / 2**n
        print("  跨窗口：%d/%d 同向为负，单侧符号检验 p=%.3f" % (neg, n, p_one))
        big = [p for p in ps if abs(p["delta"]) >= 0.20 and p["delta"] < 0]
        print("  其中幅度≥0.20 且同向：%d 个 ⇒ 独立窗口合计 p≈%.3f"
              % (len(big), 0.2 ** len(big) if big else 1.0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
