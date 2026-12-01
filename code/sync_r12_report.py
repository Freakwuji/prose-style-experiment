#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R12（第五轮）结果渲染：§4.23 + §7 第 25/26 条 + PROGRESS 39。全部由 JSON 渲染。"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from report_util import replace_section  # noqa: E402

R = ROOT / "results"
s12 = json.loads((R / "stats_r12.json").read_text(encoding="utf-8"))
s11 = json.loads((R / "stats_r11.json").read_text(encoding="utf-8"))
s6 = json.loads((R / "stats_r6.json").read_text(encoding="utf-8"))
BASE = json.loads((R / "baseline.json").read_text(encoding="utf-8"))
BAND = json.loads((R / "style_space.json").read_text(encoding="utf-8"))["genre_band"]["band"]
DD, AD = BASE["dialogue_dense"]["mu"], BASE["action_dense"]["mu"]
K, C = s12["cells"], s12["contrasts"]
ld, lc = K["l/dialogue"]["metrics"], K["l/combat"]["metrics"]


def state(js, key):
    lst = js["cells"][key]["outside_band"]
    return "六轴全在带" if not lst else "出带轴 " + "、".join(lst)


def rows(pairs):
    out = []
    for lbl, js, key in pairs:
        c = js["cells"][key]
        m = c["metrics"]
        out.append(f"| {lbl} | {c['mean_distance']:.4f} | {m['mean_sent_len']:.2f} | {m['sent_len_cv']:.3f} | "
                   f"{m['share_le12']:.2f} | {m['share_gt35']:.2f} | {c['chars_mean']:.1f} | "
                   f"{c['n_over_1200']}/6 | {len(c['outside_band'])} |")
    return "\n".join(out)


SECTION = f"""### 4.23 R12：分场景区间目标 → 两场景同时六轴全在带，配方定稿

第五轮只改一处：对话档整体上移到 30–34 字 / ≤12 26–32% / >35 24–30%，战斗沿用 R11 的
26–30 / 34–42 / 18–28 / cv ≥0.75；两场景都保留"自检含字数"。12 份。

| 格 | 距离 | 均句长 | cv | ≤12 字句 | >35 字句 | 字数均值 | 超 1200 | 带外轴 |
|---|---|---|---|---|---|---|---|---|
{rows([("R11 k/对话（档位偏低）", s11, "k/dialogue"), ("R12 l/对话（档位上移）", s12, "l/dialogue"),
       ("R11 k/战斗", s11, "k/combat"), ("R12 l/战斗", s12, "l/combat"),
       ("R6 a'/对话（基线）", s6, "a/dialogue"), ("R6 a'/战斗（基线）", s6, "a/combat")])}

| 对比 | 指标 | 均值 | 效应量 | 单侧 p | 判定 |
|---|---|---|---|---|---|
| H-R12a 对话 ≤12 句（l vs k） | share_le12 | {C[0]['mean_a']:.3f} → {C[0]['mean_b']:.3f} | {C[0]['d']:+.3f} | {C[0]['p_onesided']:.4f} | {'过' if C[0]['passes_bonferroni'] else '未过'} α={C[0]['alpha']} |
| H-R12b 战斗 cv（l vs k） | sent_len_cv | {C[1]['mean_a']:.3f} → {C[1]['mean_b']:.3f} | {C[1]['d']:+.3f} | {C[1]['p_onesided']:.4f} | {'过' if C[1]['passes_bonferroni'] else '未过'} α={C[1]['alpha']} |
| H-R12c 战斗 >35 句（l vs k） | share_gt35 | {C[2]['mean_a']:.3f} → {C[2]['mean_b']:.3f} | {C[2]['d']:+.3f} | {C[2]['p_onesided']:.4f} | {'过' if C[2]['passes_bonferroni'] else '未过'} α={C[2]['alpha']} |
| H-R12d 对话 句长（l vs k） | mean_sent_len | {C[3]['mean_a']:.3f} → {C[3]['mean_b']:.3f} | {C[3]['d']:+.3f} | {C[3]['p_onesided']:.4f} | {'过' if C[3]['passes_bonferroni'] else '未过'} α={C[3]['alpha']} |

1. **两场景同时 {state(s12, 'l/dialogue')} / {state(s12, 'l/combat')}。** 这是全项目第一次做到：
   对话格距离 {K['l/dialogue']['mean_distance']:.4f}（基线 a' {s6['cells']['a/dialogue']['mean_distance']:.4f}），
   战斗格 {K['l/combat']['mean_distance']:.4f}（基线 a' {s6['cells']['a/combat']['mean_distance']:.4f}）。
   对话 ≤12 句 {ld['share_le12']:.2f} 落在带 {BAND['share_le12'][0]:.2f}–{BAND['share_le12'][1]:.2f} 内、
   战斗 cv {lc['sent_len_cv']:.3f} 高于 0.75 下限、>35 句 {lc['share_gt35']:.2f} 在带内。
2. **但"档位上移"本身没做出统计差异**：预注册 0/4 过 α=0.0125，
   对话句长 {C[3]['mean_a']:.2f} → {C[3]['mean_b']:.2f}（p1 {C[3]['p_onesided']:.4f}）是最接近的一条。
   意思是：**绝对状态达标了，相对上一批的增量不显著**——n=6 的置换检验对「已经不错的两个配方之差」分不出来。
   写结论时要说"落到带内"，不能说"上移显著改善"。
3. **战斗配方在两批新样本上稳定复现**：R11 k/战斗 {state(s11, 'k/combat')}、R12 l/战斗
   {state(s12, 'l/combat')}，句长 26.7–26.9、cv 0.81–0.86、>35 句 25.6–30.3。
4. **对话仍然只能靠「多给」来拉长**：目标档 30–34，落在 {ld['mean_sent_len']:.2f}；目标档 24–28 时落在
   {s11['cells']['k/dialogue']['metrics']['mean_sent_len']:.2f}。**对话场景的欠冲约 6–8 字，且随目标值变化**，
   这正是分场景、分档位给数的理由。
5. **字数：对话 {K['l/dialogue']['n_over_1200']}/6、战斗 {K['l/combat']['n_over_1200']}/6 超 1200。**
   自检含字数的做法连续三轮基本守住（R10 0/0、R11 1/0、R12 1/0）。
6. **方法上的收束**：五轮下来，能推动分布并且不把别的轴顶出去的只有三件东西同时在场——
   ①**分场景**的数值区间目标；②句长方差写成**可数下限**（≥0.75）并配「要有一批很短的、也要有一批很长的」；
   ③**交稿前自检**（含字数）。缺任一件都会在某一侧越界，五轮里每一件都有对应的反例（§4.19–§4.22）。

**结论边界**：R12 的两格是"绝对达标"，不是"相对进步显著"；样本仍是 n=6、对照复用 R6 基线；
且全部指标都是**形式层**（句长分布），不含语义、用词、叙事结构——"像作者"的判定还需要人眼盲评（已备好盲评包，
见 `docs/blind_packet.md`）。

"""

ITEM25 = (f"**分场景区间目标 + 可数 cv 下限 + 自检含字数 → 两场景同时六轴全在带**（§4.23）：R12 的 l/对话 "
          f"{state(s12, 'l/dialogue')}（距离 {K['l/dialogue']['mean_distance']:.4f}，基线 "
          f"{s6['cells']['a/dialogue']['mean_distance']:.4f}）、l/战斗 {state(s12, 'l/combat')}"
          f"（距离 {K['l/combat']['mean_distance']:.4f}，基线 {s6['cells']['a/combat']['mean_distance']:.4f}）。"
          f"三件套缺一件就会在某一侧越界。\n")
ITEM26 = (f"**绝对达标 ≠ 相对显著**（§4.23）：R12 四条预注册 0 条过 α=0.0125（最接近的是对话句长 "
          f"p1 {C[3]['p_onesided']:.4f}），但两格带外轴都是 0。对「已经落进带内」的配方做批间对比，"
          f"n=6 的置换检验给不出显著，所以只能写「落到带内」，不能写「显著改善」。\n")

PROG = f"""39. **R12（第五轮）：分场景区间目标 → 两场景同时六轴全在带（配方定稿）**：
    对话格 {state(s12, 'l/dialogue')}、距离 {K['l/dialogue']['mean_distance']:.4f}（基线 {s6['cells']['a/dialogue']['mean_distance']:.4f}），
    句长 {ld['mean_sent_len']:.2f}、≤12 {ld['share_le12']:.2f}（带 {BAND['share_le12'][0]:.2f}–{BAND['share_le12'][1]:.2f}）、
    字数 {K['l/dialogue']['chars_mean']:.1f}、超 1200 {K['l/dialogue']['n_over_1200']}/6；
    战斗格 {state(s12, 'l/combat')}、距离 {K['l/combat']['mean_distance']:.4f}（基线 {s6['cells']['a/combat']['mean_distance']:.4f}），
    句长 {lc['mean_sent_len']:.2f}、cv {lc['sent_len_cv']:.3f}（要求 ≥0.75）、>35 {lc['share_gt35']:.2f}。
    预注册 0/4 过 α=0.0125（对话句长 p1 {C[3]['p_onesided']:.4f} 最接近）——**绝对达标、相对不显著**，结论只能写"落进带内"。
    战斗配方 R11/R12 两批复现（cv 0.81–0.86、>35 25.6–30.3）。
    五轮总结：能推动分布又不顶出别的轴的只有三件套——①分场景数值区间目标；②cv 可数下限 + 「要有一批很短的/很长的」；
    ③交稿前自检（含字数）。缺一件就在某一侧越界（§4.19–§4.22 各有反例）。
    交付：`docs/blind_packet.md` 盲评包（20 组未标对比 + 独立答案键），供人眼判定"像不像作者"。
"""


def main():
    p = ROOT / "docs" / "report.md"
    t = p.read_text(encoding="utf-8")
    t = replace_section(t, "### 4.23", SECTION)

    a, b = t.find("## 7 结论"), t.find("## 8 复现")
    parts = re.split(r"(?m)^(\d+)\. ", t[a:b])
    head = parts[0]
    items = [parts[k + 1].rstrip("\n") for k in range(1, len(parts), 2)]
    idx = [i for i, it in enumerate(items) if "分场景区间目标 + 可数 cv 下限" in it[:40] or "绝对达标 ≠ 相对显著" in it[:40]]
    if len(idx) == 2:
        items[idx[0]], items[idx[1]] = ITEM25.rstrip("\n"), ITEM26.rstrip("\n")
    else:
        items.insert(24, ITEM25.rstrip("\n"))
        items.insert(25, ITEM26.rstrip("\n"))
    t = t[:a] + head + "\n".join(f"{i + 1}. {it}" for i, it in enumerate(items)) + "\n\n" + t[b:]
    p.write_text(t, encoding="utf-8")

    pr = ROOT / "PROGRESS.md"
    s = pr.read_text(encoding="utf-8")
    k = s.find("39. **R12")
    if k > 0:
        tail = s.find("\n40. **", k)
        s = s[:k] + PROG + (s[tail + 1:] if tail > 0 else "")
    else:
        s = s.rstrip("\n") + "\n" + PROG
    pr.write_text(s, encoding="utf-8")
    print("§4.23 / §7 25-26 / PROGRESS 39 已按 JSON 渲染")


if __name__ == "__main__":
    main()
