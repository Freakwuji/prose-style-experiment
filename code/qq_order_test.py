"""顺序效应的正式检验（`main.md` §3.3 的 0.015 常数到底成不成立）。

## 两个量，别搞混

1. **标签位置偏置**（marginal）：把两条件合起来看 MH 与 HM 的准确率差。
   它测的是「判官是不是偏好甲」。**这个量会被正反交替设计抵消**——每篇在两种顺序下
   各判 5 窗，Δ 是跨顺序合并的，所以位置偏置在 Δ 里恰好抵消（这是 2AFC 反平衡的目的）。
2. **顺序 × 条件交互**（DiD）：`(Δ_MH − Δ_HM) / 2`。这个量**不会**被抵消。
   §3.3 里那个「0.015 的顺序偏差常数」说的就是这个量。

所以判据只能用第 2 个。本文件两个都报，但只有第 2 个进 §3.3。

## 为什么用置换检验而不是 bootstrap

DiD 的每个分析单位是 `(题面族, 篇)` 的一个四格表（条件 × 顺序，各 5 窗）。
在「顺序对条件效应没有影响」的零假设下，同一篇内部 MH 与 HM 的标签可交换，
于是可以在篇内随机交换顺序标签构造零分布 ⇒ 置换检验给出 p 值。
**这不是置信区间**，所以不违反「CI 一律从 `ci_canonical.json` 出」的纪律；
正因如此，本文件只输出 p 与点估计，不输出任何区间。

用法：
    python -X utf8 code/qq_order_test.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import qq_paired_boot as PB  # noqa: E402

OUT = ROOT / "results" / "qq_order_test.json"
NB, SEED = 8000, 0

BATCHES = [
    ("P153", "qq_p153_rank5.json", "nosim", "lean6"),
    ("P154", "qq_p154_items20.json", "nosim", "lean6"),
    ("P155", "qq_p155_xauthor.json", "nosim", "lean6"),
    ("P158", "qq_p158_abs.json", "sim", "lean6"),
    ("P159", "qq_p159_abs.json", "simback", "nosim"),
    ("P161", "qq_p161_abs.json", "simoff", "simback"),
    ("P162", "qq_p162_abs.json", "simlen", "simoff"),
    ("P163", "qq_p163_abs.json", "orphan", "simlen"),
]


def cells(rec: dict, treat: str, ctrl: str):
    """{(pair,item): {(cond,order): [correct,...]}}"""
    out: dict = {}
    for r in rec.values():
        if r["cond"] not in (treat, ctrl):
            continue
        key = (r["pair"], r["item"])
        out.setdefault(key, {}).setdefault((r["cond"], r["order"]), []).append(r["correct"])
    return {k: v for k, v in out.items()
            if all((c, o) in v for c in (treat, ctrl) for o in ("MH", "HM"))}


def did_of_table(v: dict, treat: str, ctrl: str) -> float:
    """单篇的 DiD/2 = [(treat_MH − ctrl_MH) − (treat_HM − ctrl_HM)] / 2。"""
    m = lambda c, o: float(np.mean(v[(c, o)]))  # noqa: E731
    return ((m(treat, "MH") - m(ctrl, "MH")) - (m(treat, "HM") - m(ctrl, "HM"))) / 2.0


def run(tag: str, fname: str, treat: str, ctrl: str) -> dict | None:
    path = ROOT / "results" / fname
    if not path.exists():
        print("跳过 %s（缺 %s）" % (tag, fname))
        return None
    rec = PB.load_records(path)
    tab = cells(rec, treat, ctrl)
    keys = sorted(tab)
    if not keys:
        return None

    # ── 1. 标签位置偏置（会被反平衡抵消，只作参考）──────────────
    mh = [r["correct"] for r in rec.values() if r["order"] == "MH"]
    hm = [r["correct"] for r in rec.values() if r["order"] == "HM"]
    lab = float(np.mean(mh) - np.mean(hm))

    # ── 2. 顺序 × 条件交互 DiD/2，篇内置换检验 ────────────────────
    obs = float(np.mean([did_of_table(tab[k], treat, ctrl) for k in keys]))
    rng = np.random.default_rng(SEED)
    null = np.empty(NB)
    for b in range(NB):
        vals = []
        for k in keys:
            v = tab[k]
            if rng.random() < 0.5:      # 篇内交换 MH ↔ HM 标签
                v = {(c, "MH" if o == "HM" else "HM"): x for (c, o), x in v.items()}
            vals.append(did_of_table(v, treat, ctrl))
        null[b] = float(np.mean(vals))
    p = float((np.abs(null) >= abs(obs)).mean())

    # 逐族 DiD 只为描述（单族不判定：单格二项 SE 0.13–0.20，逐对不可判，见 §2.4）
    per_pair = {}
    for k in keys:
        per_pair.setdefault(k[0], []).append(did_of_table(tab[k], treat, ctrl))
    per_pair = {p_: round(float(np.mean(v)), 4) for p_, v in sorted(per_pair.items())}

    print("%s  标签偏置 %+.4f（会被反平衡抵消，仅参考）｜顺序×条件 DiD/2 %+.4f｜置换 p = %.3f"
          % (tag, lab, obs, p))
    return {"label_bias_MH_minus_HM": round(lab, 4),
            "did_half": round(obs, 4),
            "perm_p": round(p, 3),
            "n_unit": len(keys),
            "n_perm": NB, "seed": SEED,
            "per_pair_did_half": per_pair}


def main() -> int:
    res = {}
    for tag, fname, treat, ctrl in BATCHES:
        r = run(tag, fname, treat, ctrl)
        if r:
            res[tag] = r
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT)
    print("判读：只有 did_half 与 perm_p 能进 §3.3；label_bias 是设计已抵消的量，不得用来改判 Δ。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
