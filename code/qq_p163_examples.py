# -*- coding: utf-8 -*-
"""P163 套话化替换样例附录（外审复核用）。

为什么需要它：审稿人指出「P163 的套话替换清单没有样例 ⇒ 无法复核 791→812 与 74.5% 替换率」。
本脚本从 `results/qq_p163_orphan_texts.json` 直接抽 before/after 喻体片段，生成
`paper/B线/appendix_p163_replacements.md`：计数规则 + 全量统计 + 抽样对照表。

片段定义**复用** `code/qq_p163_qc.py` 的 `spans()`（同一统计量只许一个计算入口）。
跑法：python -X utf8 code/qq_p163_examples.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from qq_p163_qc import spans  # noqa: E402

SRC = ROOT / "results" / "qq_p163_orphan_texts.json"
OUT = ROOT / "paper" / "B线" / "appendix_p163_replacements.md"
NSAMPLE = 40


def nearest(segs, pos):
    """按起点最近的片段配对（数量不等时用）。"""
    if not segs:
        return None
    return min(segs, key=lambda t: abs(t[0] - pos))[1]


def main() -> int:
    tx = json.loads(SRC.read_text(encoding="utf-8"))["texts"]
    keys = sorted(tx)

    rows = []          # (key, 原文片段, 改写后片段, 是否原样保留)
    n_b = n_o = n_same = n_pair = 0
    per_item = []

    for k in keys:
        b = spans(tx[k]["base"])
        o = spans(tx[k]["new"])
        n_b += len(b)
        n_o += len(o)
        per_item.append((k, len(b), len(o)))
        for pos, seg in b:
            kept = seg in tx[k]["new"]
            n_same += int(kept)
            if len(b) == len(o):
                # 数量相等：按顺序一一对应
                idx = [s for s, _ in b].index(pos)
                rows.append((k, seg, o[idx][1], kept))
                n_pair += 1
            else:
                alt = nearest(o, pos)
                if alt is not None:
                    rows.append((k, seg, alt, kept))
                    n_pair += 1

    rep_b = n_same / max(n_b, 1)
    mism = [x for x in per_item if x[1] != x[2]]

    L = []
    L.append("# 附录：P163 套话化替换样例（`simlen` → `orphan`）\n")
    L.append("> 由 `code/qq_p163_examples.py` 从 `results/qq_p163_orphan_texts.json` 直接生成，**禁手改**。\n"
             "> 片段定义复用 `code/qq_p163_qc.py` 的 `spans()`：触发词（好像/似的/仿佛/如同/宛如/犹如/像）之后，"
             "到最近句末或逗号、上限 26 字、长度 ≥3 字。**同一统计量只有这一个入口**。\n")
    L.append("## 全量统计（可复算）\n")
    L.append("| 量 | 值 |\n|---|---|")
    L.append("| 篇数 | %d（A–F 六族 × 20 篇） |" % len(keys))
    L.append("| `simlen` 片段数 | **%d** |" % n_b)
    L.append("| `orphan` 片段数 | **%d** |" % n_o)
    L.append("| 片段数变化 | %+d（%+.1f%%） |" % (n_o - n_b, 100.0 * (n_o - n_b) / max(n_b, 1)))
    L.append("| 原喻体**原样保留**的片段 | %d / %d = **%.1f%%**（⇒ 被替换 %.1f%%） |"
             % (n_same, n_b, 100 * rep_b, 100 * (1 - rep_b)))
    L.append("| 两臂片段数**相等**的篇 | %d / %d（其余 %d 篇数量不等，按起点最近配对） |"
             % (len(keys) - len(mism), len(keys), len(mism)))
    L.append("")
    L.append("⚠️ 说明两件事：\n"
             "1. 片段数 **%d → %d** 不是严格不变（+%.1f%%）——正文 §3.5 与局限里都写的是「数量**近似**按住」；\n"
             "2. 「原样保留 %.1f%%」按**字符串包含**判定（原片段作为子串出现在改写后全文中），"
             "这是宽松口径：若原片段被搬动位置也算保留。\n"
             % (n_b, n_o, 100.0 * (n_o - n_b) / max(n_b, 1), 100 * rep_b))

    L.append("## 抽样对照（前 %d 条，跨族均匀取）\n" % NSAMPLE)
    step = max(len(rows) // NSAMPLE, 1)
    pick = rows[::step][:NSAMPLE]
    L.append("| # | 篇 | `simlen` 原喻体 | `orphan` 改写后 | 原样保留 |\n|---|---|---|---|---|")
    for i, (k, seg, alt, kept) in enumerate(pick, 1):
        L.append("| %d | %s | %s | %s | %s |" % (i, k.replace("|", "/"), seg, alt, "是" if kept else "否"))
    L.append("")
    L.append("## 怎么复核\n")
    L.append("```\npython -X utf8 code/qq_p163_qc.py        # 片段数与跨篇重复度\n"
             "python -X utf8 code/qq_p163_examples.py  # 本附录（样例表）\n```\n")
    L.append("两脚本读同一个 `results/qq_p163_orphan_texts.json`，片段定义同一份 `spans()`；"
             "任何数字对不上就说明正文与数据脱钩。\n")

    OUT.write_text("\n".join(L), encoding="utf-8")
    print("已写 %s（%d 行）" % (OUT, len(L)))
    print("片段 %d → %d（%+.1f%%）；原样保留 %.1f%%；片段数相等篇 %d/%d"
          % (n_b, n_o, 100.0 * (n_o - n_b) / max(n_b, 1), 100 * rep_b,
             len(keys) - len(mism), len(keys)))
    # 与正文口径对账：正文写 791→812、原样保留率 25.5%
    for got, want, name in ((n_b, 791, "simlen 片段"), (n_o, 812, "orphan 片段")):
        if got != want:
            print("❌ %s 实测 %d，正文写 %d" % (name, got, want))
            return 1
    if abs(rep_b - 0.255) > 0.005:
        print("❌ 原样保留率实测 %.3f，正文写 0.255" % rep_b)
        return 1
    print("✅ 与正文的 791→812 与 25.5% 一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
