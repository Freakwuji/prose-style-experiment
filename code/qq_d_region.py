"""P104：用同一把"粒度"尺子查 `|d|`（预注册 `plans/387`）。

|d| = ||(mean_group - mean_人类全体) / sd_人类||₂
人类侧切成 120 窗区段，机器侧用 4 批（s1），并报"纯抽样"对照
（每位作者随机抽 120 窗 N 次 ⇒ 均值位移的抽样噪声分布）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
from qq_human_band import windows  # noqa: E402

OUT = ROOT / "results" / "qq_d_region.json"
WIN = ROOT / "results" / "qq_human_win_feats.json"
MC = ROOT / "results" / "qq_M_win_feats2.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
BLK = 120
NDRAW = 400


def main() -> int:
    d = json.loads(WIN.read_text(encoding="utf-8"))
    base = {a: np.array(v, float) for a, v in d.items()}
    raw = (ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt").read_bytes()
    for enc in ("utf-8-sig", "gb18030", "utf-16"):
        try:
            txt = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    base["刘慈欣"] = np.array([[B.feat(s)[k] for k in AX] for s in windows(txt)[:120]], float)

    Hall = np.vstack(list(base.values()))
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)

    def dd(X):
        return float(np.linalg.norm((X.mean(0) - mu) / sd))

    print("=== 旧口径：作者聚合体 |d| ===")
    agg = {}
    for a, v in base.items():
        agg[a] = dd(v)
        print("  %-4s (n=%4d) |d| %.3f" % (a, len(v), agg[a]))
    res = {"agg": agg, "regions": [], "machine": [], "sampling": {}}

    print("\n=== 新口径：120 窗区段 |d| ===")
    rng = np.random.default_rng(5)
    for a, v in base.items():
        k = max(1, len(v) // BLK)
        regs = []
        for i in range(k):
            seg = v[i * BLK:(i + 1) * BLK]
            if len(seg) < 60:
                continue
            val = dd(seg)
            regs.append((i, len(seg), val))
            res["regions"].append({"parent": a, "blk": i, "n": int(len(seg)), "abs_d": val})
            print("  %-4s blk%-2d n=%3d |d| %.3f" % (a, i, len(seg), val))
        # 纯抽样对照：同作者随机抽 BLK 窗
        if len(v) >= BLK:
            draws = [dd(v[rng.choice(len(v), BLK, replace=False)]) for _ in range(NDRAW)]
            res["sampling"][a] = {"mean": float(np.mean(draws)), "sd": float(np.std(draws, ddof=1)),
                                  "p95": float(np.percentile(draws, 95)),
                                  "max": float(np.max(draws))}
            if len(regs) >= 2:
                vals = [r[2] for r in regs]
                print("       真实区段 [%.3f, %.3f] SD %.3f ｜ 纯抽样(400 次) 均值 %.3f SD %.3f P95 %.3f"
                      % (min(vals), max(vals), np.std(vals, ddof=1),
                         res["sampling"][a]["mean"], res["sampling"][a]["sd"], res["sampling"][a]["p95"]))
            else:
                print("       纯抽样(400 次) 均值 %.3f SD %.3f P95 %.3f"
                      % (res["sampling"][a]["mean"], res["sampling"][a]["sd"],
                         res["sampling"][a]["p95"]))

    M = json.loads(MC.read_text(encoding="utf-8"))
    bytag = {}
    for r in M:
        if r["scene"] == "s1":
            bytag.setdefault(r["tag"], []).append(r["x"])
    print("\n=== 机器（120 窗/批）===")
    for tag, xs in sorted(bytag.items()):
        val = dd(np.array(xs, float))
        res["machine"].append({"tag": tag, "n": len(xs), "abs_d": val})
        print("  %-14s n=%3d |d| %.3f" % (tag, len(xs), val))

    rmax = max(r["abs_d"] for r in res["regions"])
    rtop = max(res["regions"], key=lambda r: r["abs_d"])
    mmin = min(r["abs_d"] for r in res["machine"])
    mmean = float(np.mean([r["abs_d"] for r in res["machine"]]))
    print("\n人类区段最大 %.3f（%s blk%d）；机器 min %.3f / mean %.3f"
          % (rmax, rtop["parent"], rtop["blk"], mmin, mmean))
    if rmax < mmin:
        vd = "Y1 ✅ |d| 不受粒度影响，机器确实更偏离人类中心"
    elif rmax >= mmean:
        vd = "Y2 ❗ 与 p 同病：人类区段也能到机器水平"
    else:
        vd = "Y3 不确定（落在 min 与 mean 之间）"
    print("==> " + vd)

    # 抽样噪声上界：各作者 P95 的最大值
    p95max = max(v["p95"] for v in res["sampling"].values())
    print("纯抽样 P95 最大 %.3f ⇒ 若人类区段最大值不超过它，就不能排除「只是抽样噪声」。" % p95max)

    res.update({"region_max": rmax, "region_top": rtop, "machine_min": mmin,
                "machine_mean": mmean, "verdict": vd, "sampling_p95_max": p95max})
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
