"""本世代配置全景（**显式白名单**，不与老世代/别 pipeline 的批次比较）。

为什么必须白名单：`results/pool_n19/` 里同时存在 150/200/240/300/480/720 份的批次、
老 pipeline 的 `c_*`/`s1_*`/`r*`/`v*` 批次，以及 A 线的批次。
按"目录名里含 lean6"去挑参照会混进 `c_lean6_150`（AUC 0.9945）这种完全不同世代的东西。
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
from qq_author_auc import half_auc  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_panorama_bline.json"

# 本世代（n=200、deepseek-flash、state 骨架、场景 1 除注明）B 线配置
WHITE = [
    ("lean6_b2_200", "lean6 重测"),
    ("lean6_b3_200", "lean6 重测"),
    ("p64L_200", "lean6 换 seed"),
    ("p72L_200", "lean6 换 seed"),
    ("p84_cal_200", "配额：恰好 3 处比喻"),
    ("p84b_only3_200", "配额：only3"),
    ("p76_qwen_200", "换模型 qwen-flash"),
    ("p88_slen_200", "逐句下限 20 字"),
    ("p89_tail_200", "计数式长尾"),
    ("p90_pos_200", "位置式长尾"),
    ("p91_sc3_200", "场景 3（非场景 1）"),
]


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw: dict[str, list] = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.vstack([np.array(v, float) for v in byw.values()])
    mu, sd = H.mean(0), H.std(0, ddof=1)

    rows = []
    for tag, desc in WHITE:
        if not (POOL / tag).exists():
            print("缺批：%s" % tag)
            continue
        M = feats_tag(tag)
        rows.append((tag, desc, len(list((POOL / tag).glob("*.md"))),
                     float(np.linalg.norm((M.mean(0) - mu) / sd)),
                     float(half_auc(H, M, 240, seed=777))))
    rows.sort(key=lambda r: r[4])
    print("%-18s %-22s %4s %7s %7s" % ("批", "配置", "n", "|d|", "AUC"))
    for t, desc, n, l2, auc in rows:
        print("%-18s %-22s %4d %7.3f %7.4f" % (t, desc, n, l2, auc))

    base = [r for r in rows if r[1].startswith(("lean6", "lean6 换 seed"))]
    b_auc = float(np.mean([r[4] for r in base]))
    b_l2 = float(np.mean([r[3] for r in base]))
    print("\nlean6 参照（%d 批）：AUC %.4f ｜ |d| %.3f" % (len(base), b_auc, b_l2))
    dom = [r for r in rows if r[4] < b_auc and r[3] < b_l2]
    print("同时优于 lean6 的配置：%s" % ("、".join(r[0] for r in dom) if dom else "**一个都没有**"))
    print("AUC 低于 lean6 的配置：%s"
          % ("、".join("%s(%.4f)" % (r[0], r[4]) for r in rows if r[4] < b_auc) or "无"))
    OUT.write_text(json.dumps([{"tag": t, "desc": d, "n": n, "l2": l2, "auc": a}
                               for t, d, n, l2, a in rows], ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
