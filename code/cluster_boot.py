# -*- coding: utf-8 -*-
"""H 带的**作品级 cluster bootstrap**：169 部作品不是 169 个独立样本。

## 为什么必须做
`results/h_band_windows_lead.json` 的 360 个窗口只来自 169 部作品（同一部作品最多贡献 6 个
窗口，且同作者内部题材/时序相关）。把 360 当独立样本算出的百分位与 KS p 值**低估不确定性**。
本脚本按**作品**重采样（整簇取走，不拆窗口），给出：

1. 五根离散度轴 P25 / 中位 / P75 的 95% 区间（cluster）与窗口级 bootstrap 区间（naive），
   以及两者的宽度比 = **设计效应**；
2. L 带 vs H 带的 KS：naive 置换 p（一次性，与 `h_band_lead.py` 同实现）对比
   **cluster bootstrap 下的拒绝率** P(D > D_crit)。拒绝率仍高 → 结论对作品级重采样稳健；
   掉到 0.05 附近 → 那条「L≠H」应作废。

## 不做
- 不重算 1c / 自检 A（那是检验校准，不是带子估计）；
- 不对 L 带做 cluster（L 带是**单个合集文件**，作品边界没有逐窗口映射，做了就是编）。

用法：`python code/cluster_boot.py [--b 2000] [--seed 7]` → `results/cluster_boot.json`
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import gate_calibration as gc                            # noqa: E402

BAND_JSON = ROOT / "results" / "h_band_windows_lead.json"
OUT = ROOT / "results" / "cluster_boot.json"
AXES = list(gc.DISPERSION_AXES)
# **精度是判据的一部分，不是打印格式**：这五根轴都是小整数比值（如 1/6 = 16.667%），
# L 与 H 由不同代码路径算出，最后几位浮点噪声不同。不先归到同一网格，同一分数在两侧
# 「不相等」，结值就不合并，KS 的 D 会被虚增（实测 para_end_short10%：D 0.1517 vs 0.1211，
# 置换 p 0.003 vs 0.045 —— 能把「边缘」错判成「显著」）。统一归到 4 位小数。
QUANT = 4


def qz(x: float) -> float:
    return round(float(x), QUANT)


def norm(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        d = dict(r)
        for ax in AXES:
            if d.get(ax) is not None:
                d[ax] = qz(d[ax])
        out.append(d)
    return out


def q(xs: list[float], p: float) -> float:
    """与 gate_axes.pct 同口径（线性插值），保证与本文件其它百分位可比。"""
    return gc.pct(xs, p)


def boot_percentiles(rows: list[dict], unit: str, b: int, rng: random.Random):
    """unit='work' → 整簇重采样；unit='window' → 逐窗口重采样（naive 对照）。"""
    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        groups.setdefault((r["author"], r["work"]), []).append(r)
    keys = list(groups)
    n = len(rows)
    out = {}
    for ax in AXES:
        vals = {"P25": [], "中位": [], "P75": []}
        for _ in range(b):
            if unit == "work":
                pick = [groups[rng.choice(keys)] for _ in range(len(keys))]
                sample = [r for g in pick for r in g]
            else:
                sample = [rows[rng.randrange(n)] for _ in range(n)]
            xs = [r[ax] for r in sample if r.get(ax) is not None]
            if len(xs) < 10:
                continue
            vals["P25"].append(q(xs, 0.25))
            vals["中位"].append(q(xs, 0.50))
            vals["P75"].append(q(xs, 0.75))
        out[ax] = {k: [round(q(v, 0.025), 3), round(q(v, 0.975), 3)] for k, v in vals.items() if v}
        out[ax]["_n"] = len(vals["中位"])
    return out


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                                    # noqa: BLE001
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--b", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    rng = random.Random(a.seed)

    H = norm(json.loads(BAND_JSON.read_text(encoding="utf-8"))["windows"])
    L = norm(gc.author_windows())
    works = len({(r["author"], r["work"]) for r in H})
    print(f"H 带 {len(H)} 窗口 / {works} 部作品；L 带 {len(L)} 窗口（单合集，作品边界不可映射）")

    print(f"\n=== 1 作品级 cluster bootstrap（B={a.b}）vs 窗口级 naive ===")
    print(f"{'轴':<20}{'中位':>8}{'cluster 95%':>20}{'naive 95%':>20}{'设计效应':>9}")
    cl = boot_percentiles(H, "work", a.b, rng)
    nv = boot_percentiles(H, "window", a.b, rng)
    rows = []
    for ax in AXES:
        xs = [r[ax] for r in H if r.get(ax) is not None]
        med = q(xs, 0.50)
        c, v = cl[ax]["中位"], nv[ax]["中位"]
        wc, wn = c[1] - c[0], v[1] - v[0]
        de = (wc / wn) if wn else float("nan")
        rows.append({"轴": ax, "中位": med, "cluster": c, "naive": v, "设计效应": round(de, 2)})
        print(f"{ax:<20}{med:>8.3f}{f'[{c[0]:.3f}, {c[1]:.3f}]':>20}"
              f"{f'[{v[0]:.3f}, {v[1]:.3f}]':>20}{de:>9.2f}")

    print(f"\n=== 2 L vs H 的 KS：置换 p 与作品级重采样下的拒绝率 ===")
    print(f"{'轴':<20}{'D':>8}{'置换p':>9}{'D_crit':>9}{'拒绝率':>9}{'判定':>8}")
    lv = {}
    for ax in AXES:
        dl = [r[ax] for r in L if r.get(ax) is not None]
        dh = [r[ax] for r in H if r.get(ax) is not None]
        d_obs = gc.ks_2samp(dl, dh)[0]
        p_obs = gc.ks_perm_p(dl, dh, 2000, a.seed + len(ax))
        # 置换零分布临界值（α=0.05，单侧）
        null = []
        pool = dl + dh
        for _ in range(400):
            rng.shuffle(pool)
            null.append(gc.ks_2samp(pool[:len(dl)], pool[len(dl):])[0])
        null.sort()
        d_crit = null[int(0.95 * len(null)) - 1]
        # 作品级重采样 H：D 还过不过临界值
        groups: dict[tuple, list[dict]] = {}
        for r in H:
            groups.setdefault((r["author"], r["work"]), []).append(r)
        keys = list(groups)
        hit = 0
        for _ in range(a.b):
            smp = [r[ax] for _ in range(len(keys)) for r in groups[rng.choice(keys)]
                   if r.get(ax) is not None]
            if len(smp) < 10:
                continue
            if gc.ks_2samp(dl, smp)[0] > d_crit:
                hit += 1
        rej = hit / a.b
        verdict = "稳健" if rej >= 0.9 else ("边缘" if rej >= 0.5 else "**不稳健**")
        lv[ax] = {"D": round(d_obs, 4), "perm_p": round(p_obs, 4),
                  "D_crit": round(d_crit, 4), "拒绝率": round(rej, 3)}
        print(f"{ax:<20}{d_obs:>8.3f}{p_obs:>9.4f}{d_crit:>9.3f}{rej:>9.1%}{verdict:>8}")

    out = {"meta": {"带": "H 带（何夕/王晋康/韩松，360 窗口 / "
                          f"{works} 部作品）", "方法": "按作品整簇重采样 (cluster bootstrap)",
                    "B": a.b, "seed": a.seed, "生成": "2026-12-02",
                    "注意": "设计效应按中位数的 95% 区间宽度比估计；L 带未做 cluster（作品边界不可映射）"},
           "percentiles": rows, "L_vs_H": lv}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n→ {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

