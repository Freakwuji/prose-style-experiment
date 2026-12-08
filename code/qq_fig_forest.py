"""B 线主图：各批 Δ 与双口径 CI 的森林图。

硬约束 #2：图上的每个数字都必须由脚本从 summary/台账 JSON 读取后渲染，禁止手改。
数据源：`results/results.json` 的 `batches` 段（由 `code/qq_s8_ledger.py` 从 records 生成）。

用法：python -X utf8 code/qq_fig_forest.py
输出：`paper/B线/fig1_forest.png` + 同名 `.txt`（图注与所用数值，便于对账）
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

# (批次键, 图中标签, 干预方向)
ORDER = [
    ("P153", "P153 禁比喻（何夕）", +1),
    ("P154", "P154 禁比喻（何夕 篇20–39）", +1),
    ("P155", "P155 禁比喻（王晋康）", +1),
    ("P158", "P158 加比喻（lean6→sim）", -1),
    ("P159", "P159 加比喻（nosim→simback）", -1),
    ("P161", "P161 只拆比喻（simback→simoff）", +1),
    ("P162", "P162 加比喻·篇幅按住（simoff→simlen）", -1),
    ("P163", "P163 孤立比喻·套话化喻体（simlen→orphan）", +1),
]


def main() -> int:
    d = json.loads((ROOT / "results" / "results.json").read_text(encoding="utf-8"))
    b = d.get("batches", {})
    rows = []
    for key, label, sign in ORDER:
        if key not in b:
            continue
        e = b[key]
        if e.get("status") == "in_progress" or "delta" not in e:
            continue
        rows.append((label, e["delta"], e["ci_twoway"], e["ci_item"], e["n_call"], sign))
    if not rows:
        print("没有可画的数据")
        return 1

    fig, ax = plt.subplots(figsize=(9.2, 0.62 * len(rows) + 1.9))
    ys = list(range(len(rows)))[::-1]
    for y, (label, delta, ci2, ci1, n, sign) in zip(ys, rows):
        color = "#1f6fb4" if delta > 0 else "#c0392b"
        ax.plot([ci2[0], ci2[1]], [y, y], color=color, lw=3.0, alpha=0.35, solid_capstyle="round")
        ax.plot([ci1[0], ci1[1]], [y, y], color=color, lw=1.2, alpha=0.75, solid_capstyle="round")
        ax.plot([delta], [y], "o", color=color, ms=7, zorder=5)
        ax.text(1.005, y, "%+.4f  [%+.3f, %+.3f]  n=%d" % (delta, ci2[0], ci2[1], n),
                transform=ax.get_yaxis_transform(), va="center", fontsize=8.2)
    ax.axvline(0, color="black", lw=0.9)
    ax.set_yticks(ys)
    ax.set_yticklabels([r[0] for r in rows], fontsize=9)
    ax.set_xlabel("Δ 准确率 = acc(处理臂) − acc(对照臂)；← 更易被骗  更容易识破 →", fontsize=9.5)
    ax.set_title("B 线：比喻相关干预对 LLM 判官 2AFC 准确率的影响\n"
                 "粗线 = 双向聚类 95%CI（对+篇，主口径）；细线 = 篇聚类 95%CI（敏感性口径）",
                 fontsize=10.5)
    ax.grid(axis="x", ls=":", alpha=0.45)
    ax.set_xlim(min(r[3][0] for r in rows) - 0.02, max(r[3][1] for r in rows) + 0.02)
    fig.subplots_adjust(left=0.30, right=0.72, top=0.88, bottom=0.13)

    out = ROOT / "paper" / "B线"
    out.mkdir(parents=True, exist_ok=True)
    png = out / "fig1_forest.png"
    fig.savefig(png, dpi=200)
    plt.close(fig)

    cap = ["# 图 1 数据来源（脚本生成，禁手改）", "",
           "渲染脚本：`code/qq_fig_forest.py`",
           "数据源：`results/results.json` 的 `batches` 段",
           "CI：`code/qq_paired_boot.py`（配对聚类重采样，plans/463）；双向口径见 plans/466", "",
           "| 批次 | Δ | 双向 95%CI | 篇 95%CI | n |", "|---|---|---|---|---|"]
    for label, delta, ci2, ci1, n, _s in rows:
        cap.append("| %s | %+.4f | [%+.4f, %+.4f] | [%+.4f, %+.4f] | %d |"
                   % (label, delta, ci2[0], ci2[1], ci1[0], ci1[1], n))
    (out / "fig1_forest.txt").write_text("\n".join(cap) + "\n", encoding="utf-8")
    print("已渲染 %s（%d 批）与图注 txt" % (png, len(rows)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
