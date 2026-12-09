# -*- coding: utf-8 -*-
"""五臂两两 DiD：把「按绝对值最大」从排序升级为可判定比较（零新判定）。

    python -X utf8 code/qq_did_163_vs_161.py

外审最可能致命的一句是：「从五个臂里挑最大的那个当标题」。逐次判定记录全在盘里，
所以在**同一批 120 篇、同一批 100 窗、同一批呈现顺序**上可以逐篇配对地比较效应量本身。

**口径**（与 `code/qq_paired_boot.py` 一致，不另立算法）：
- Δ_arm = acc(处理) − acc(对照)，正 = 处理把识破率推高（与各批 summary 的 `delta` 同向，
  这样 P161 = +0.0350、P163 = +0.1317 可直接对照）。
- 臂表：P158 `lean6`→`sim`；P159 `nosim`→`simback`；P161 `simoff`→`simback`；
  P162 `simoff`→`simlen`；P163 `orphan`→`simlen`。
- 重采样单位 = **篇**（pair × item = 120），两臂共用同一组抽样索引；`n_boot=8000, seed=0`。
- DiD(目标 − 其它) = 逐篇配对差之差；对「目标 vs 其余四臂」做 **Holm 校正**
  （按 bootstrap 双侧 p 值排序， família = 4 次比较）。
- 另报双向口径（先族后篇）与逐族符号。

**边界**：五个臂是**五个不同的复合操纵**，DiD 只回答「同一批刺激上两个臂的效应量是否可区分」，
不是同一操纵的两种剂量，也不能读作 C 的独立贡献。
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
NB, SEED = 8000, 0
PAIRS = ("A", "B", "C", "D", "E", "F")
ARMS = {
    "P158": ("results/qq_p158_abs.json", "lean6", "sim"),
    "P159": ("results/qq_p159_abs.json", "nosim", "simback"),
    "P161": ("results/qq_p161_abs.json", "simoff", "simback"),
    "P162": ("results/qq_p162_abs.json", "simoff", "simlen"),
    "P163": ("results/qq_p163_abs.json", "orphan", "simlen"),
}
TARGET = "P163"


def per_item(rec: dict) -> dict:
    out: dict = {}
    for r in rec.values():
        out.setdefault((r["pair"], r["item"]), {}).setdefault(r["cond"], []).append(r["correct"])
    return out


def load_arm(rel: str, treat: str, ctrl: str) -> dict:
    it = per_item(json.loads((ROOT / rel).read_text(encoding="utf-8"))["records"])
    cell = {k: {c: float(np.mean(v)) for c, v in d.items()} for k, d in it.items()}
    acc_t = float(np.mean([v[treat] for v in cell.values()]))
    acc_c = float(np.mean([v[ctrl] for v in cell.values()]))
    return {"cell": cell, "treat": treat, "ctrl": ctrl,
            "acc_treat": acc_t, "acc_ctrl": acc_c, "delta": acc_t - acc_c}


def did_map(a: dict, b: dict) -> dict:
    keys = sorted(set(a["cell"]) & set(b["cell"]))
    out = {}
    for k in keys:
        da = a["cell"][k][a["treat"]] - a["cell"][k][a["ctrl"]]
        db = b["cell"][k][b["treat"]] - b["cell"][k][b["ctrl"]]
        out[k] = db - da
    return out


def boot_ci(did: dict, two_way: bool = False) -> tuple:
    keys = sorted(did)
    vals = np.array([did[k] for k in keys])
    rng = np.random.default_rng(SEED)
    boot = np.empty(NB)
    if not two_way:
        for b in range(NB):
            boot[b] = vals[rng.integers(0, len(vals), len(vals))].mean()
    else:
        by_pair = {p: np.array([did[k] for k in keys if k[0] == p]) for p in PAIRS}
        for b in range(NB):
            ps = rng.integers(0, len(PAIRS), len(PAIRS))
            boot[b] = np.mean([by_pair[PAIRS[i]][rng.integers(0, len(by_pair[PAIRS[i]]),
                                                             len(by_pair[PAIRS[i]]))].mean()
                               for i in ps])
    return boot, [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))]


def boot_p(boot: np.ndarray, point: float) -> float:
    """双侧 bootstrap p：零分布以 0 为中心镜像。"""
    centered = boot - point
    return float(min(1.0, 2 * min((centered >= abs(point)).mean(), (centered <= -abs(point)).mean())
                     + 1.0 / NB))


def holm(pvals: dict) -> dict:
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m, out, prev = len(items), {}, 0.0
    for i, (k, p) in enumerate(items):
        adj = min(1.0, max(prev, p * (m - i)))
        out[k] = adj
        prev = adj
    return out


def main() -> int:
    arms = {n: load_arm(*ARMS[n]) for n in ARMS}
    for n in ARMS:
        a = arms[n]
        print("%s  acc(%s)=%.4f  acc(%s)=%.4f  Δ=%+.4f"
              % (n, a["treat"], a["acc_treat"], a["ctrl"], a["acc_ctrl"], a["delta"]))

    rows, pvals = {}, {}
    for other in [n for n in ARMS if n != TARGET]:
        did = did_map(arms[other], arms[TARGET])
        point = float(np.mean(list(did.values())))
        boot, ci = boot_ci(did)
        _b2, ci2 = boot_ci(did, two_way=True)
        rows[other] = {
            "did": round(point, 4),
            "ci_item": [round(x, 4) for x in ci],
            "hw_item": round((ci[1] - ci[0]) / 2, 4),
            "ci_twoway": [round(x, 4) for x in ci2],
            "hw_twoway": round((ci2[1] - ci2[0]) / 2, 4),
            "per_pair": {p: round(float(np.mean([v for k, v in did.items() if k[0] == p])), 4)
                         for p in PAIRS},
            "n_pos": sum(1 for p in PAIRS
                         if np.mean([v for k, v in did.items() if k[0] == p]) > 0),
            "p_boot": round(boot_p(boot, point), 4),
        }
        pvals[other] = rows[other]["p_boot"]
        print("DiD(%s − %s) = %+.4f  篇CI [%+.4f,%+.4f]  双向CI [%+.4f,%+.4f]  同向 %d/6  p=%.4f"
              % (TARGET, other, point, ci[0], ci[1], ci2[0], ci2[1],
                 rows[other]["n_pos"], rows[other]["p_boot"]))
    padj = holm(pvals)
    for k in rows:
        rows[k]["p_holm"] = round(padj[k], 4)
    print("Holm 校正后：%s" % {k: rows[k]["p_holm"] for k in rows})

    out = {
        "meta": {
            "what": "五臂两两 DiD（目标 P163 vs 其余四臂），零新判定的事后补充分析",
            "why": "把「五臂里按绝对值最大」从排序升级为可判定的比较",
            "orientation": "Δ_arm = acc(处理) − acc(对照)，与各批 summary 的 delta 同向",
            "arms": {n: {"treat": arms[n]["treat"], "ctrl": arms[n]["ctrl"],
                         "acc_treat": round(arms[n]["acc_treat"], 4),
                         "acc_ctrl": round(arms[n]["acc_ctrl"], 4),
                         "delta": round(arms[n]["delta"], 4)} for n in ARMS},
            "unit": "篇（pair×item=120），两臂共用抽样索引；n_boot=8000,seed=0",
            "multiplicity": "Holm，família = 目标 vs 其余四臂的 4 次比较",
            "limit": "五个臂是五个不同的复合操纵；DiD 只回答「同一批刺激上效应量是否可区分」，"
                     "不是同一操纵的两种剂量，也不能读作 C 的独立贡献",
        },
        "target": TARGET,
        "delta_arm": {n: round(arms[n]["delta"], 4) for n in ARMS},
        "vs": rows,
    }
    (ROOT / "results/qq_did_163_vs_arms.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("⇒ 已写 results/qq_did_163_vs_arms.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
