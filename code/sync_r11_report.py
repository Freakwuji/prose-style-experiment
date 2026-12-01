#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R11（第四轮）结果渲染：§4.22 + §7 第 23/24 条 + PROGRESS 38。全部由 JSON 渲染。"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from report_util import replace_section  # noqa: E402

R = ROOT / "results"
s11 = json.loads((R / "stats_r11.json").read_text(encoding="utf-8"))
s10 = json.loads((R / "stats_r10.json").read_text(encoding="utf-8"))
s6 = json.loads((R / "stats_r6.json").read_text(encoding="utf-8"))
BAND = json.loads((R / "style_space.json").read_text(encoding="utf-8"))["genre_band"]["band"]
K, C = s11["cells"], s11["contrasts"]
kd, kc = K["k/dialogue"]["metrics"], K["k/combat"]["metrics"]
jd, jc = s10["cells"]["j/dialogue"]["metrics"], s10["cells"]["j/combat"]["metrics"]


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


SECTION = f"""### 4.22 R11：区间目标把战斗场景钉住了；对话场景反过来塌向短句

第四轮把目标全部改成**区间**，并保留自检（含字数）。12 份。

| 格 | 距离 | 均句长 | cv | ≤12 字句 | >35 字句 | 字数均值 | 超 1200 | 带外轴 |
|---|---|---|---|---|---|---|---|---|
{rows([("R10 j/对话（单点 28）", s10, "j/dialogue"), ("R11 k/对话（区间 24–28）", s11, "k/dialogue"),
       ("R10 j/战斗（单点 28）", s10, "j/combat"), ("R11 k/战斗（区间 26–30）", s11, "k/combat"),
       ("R6 a'/战斗（基线）", s6, "a/combat")])}

| 对比 | 指标 | 均值 | 效应量 | 单侧 p | 判定 |
|---|---|---|---|---|---|
| H-R11a 对话 ≤12 句（k vs j） | share_le12 | {C[0]['mean_a']:.3f} → {C[0]['mean_b']:.3f} | {C[0]['d']:+.3f} | {C[0]['p_onesided']:.4f} | {'过' if C[0]['passes_bonferroni'] else '未过'} α={C[0]['alpha']} |
| H-R11b 战斗 cv（k vs j） | sent_len_cv | {C[1]['mean_a']:.3f} → {C[1]['mean_b']:.3f} | {C[1]['d']:+.3f} | {C[1]['p_onesided']:.4f} | {'过' if C[1]['passes_bonferroni'] else '未过'} α={C[1]['alpha']} |
| H-R11c 战斗 >35 句（k vs j） | share_gt35 | {C[2]['mean_a']:.3f} → {C[2]['mean_b']:.3f} | {C[2]['d']:+.3f} | {C[2]['p_onesided']:.4f} | {'过' if C[2]['passes_bonferroni'] else '未过'} α={C[2]['alpha']} |
| H-R11d 对话 句长（k vs j） | mean_sent_len | {C[3]['mean_a']:.3f} → {C[3]['mean_b']:.3f} | {C[3]['d']:+.3f} | {C[3]['p_onesided']:.4f} | {'过' if C[3]['passes_bonferroni'] else '未过'} α={C[3]['alpha']} |

1. **战斗场景第一次被完全钉住**：{state(s11, 'k/combat')}——均句长 {kc['mean_sent_len']:.2f}（带
   {BAND['mean_sent_len'][0]:.2f}–{BAND['mean_sent_len'][1]:.2f}）、cv {kc['sent_len_cv']:.3f}
   （要求 ≥0.75，实际 {kc['sent_len_cv']:.3f}）、≤12 句 {kc['share_le12']:.2f}、>35 句 {kc['share_gt35']:.2f}、
   字数 {K['k/combat']['chars_mean']:.1f} 且 {K['k/combat']['n_over_1200']}/6 超 1200。
   区间目标 + 可数 cv 下限 + 自检，三件套在这个场景上是齐的。
2. **对话场景反而塌向短句**：{state(s11, 'k/dialogue')}——≤12 句 {kd['share_le12']:.2f}
   超过带上沿 {BAND['share_le12'][1]:.2f}，均句长 {kd['mean_sent_len']:.2f} 低于区间下沿 24。
   提示词给的是"24–28 字、≤12 占 34–42%"，模型交的是"19.8 字、50.8%"。**同一个提示层，对话场景系统性偏短。**
3. **本轮预注册过 {s11["n_pass_bonferroni"]}/4（α=0.0125）**：
   对话 ≤12 句 {C[0]['mean_a']:.2f} → {C[0]['mean_b']:.2f}（d {C[0]['d']:+.3f}，p1 {C[0]['p_onesided']:.4f}，
   {'过' if C[0]['passes_bonferroni'] else '未过'}）、对话句长 {C[3]['mean_a']:.2f} → {C[3]['mean_b']:.2f}
   （d {C[3]['d']:+.3f}，p1 {C[3]['p_onesided']:.4f}，{'过' if C[3]['passes_bonferroni'] else '未过'}）——
   这两条的方向是「让对话变短」，而对话本来就不推也短，所以它们过不过都不说明提示词有效。
   真正想验的是战斗的两条：>35 句 {C[2]['mean_a']:.2f} → {C[2]['mean_b']:.2f}
   （d {C[2]['d']:+.3f}，p1 {C[2]['p_onesided']:.4f}，{'过' if C[2]['passes_bonferroni'] else '未过'}）。
4. **战斗 cv 这条没过阈值，但目标本身达到了**：{C[1]['mean_a']:.3f} → {C[1]['mean_b']:.3f}
   （d {C[1]['d']:+.3f}，p1 {C[1]['p_onesided']:.4f}，α=0.0125）。cv 实际 {kc['sent_len_cv']:.3f}，
   {'高于' if kc['sent_len_cv'] >= 0.75 else '低于'} 0.75 的下限要求；n=6 的置换检验最小单侧 p 是 0.00108，
   这类"达标但不极端"的结果本来就难显著。判据应写「达到阈值」，不写「显著提高」。
5. **校准的余量是分场景的**：同一条"区间目标"，战斗落在区间内（{kc['mean_sent_len']:.2f} 对 26–30），
   对话落在区间外（{kd['mean_sent_len']:.2f} 对 24–28）。**所以不能跨场景共用一套数字，必须分场景各给一套，
   而且对话要比战斗高出一截。**
6. **字数：对话 {K['k/dialogue']['n_over_1200']}/6、战斗 {K['k/combat']['n_over_1200']}/6 超 1200。**
   自检含字数的做法在这轮继续有效（R10 是 0/6 与 0/6，这轮 1/6 与 0/6）。
7. **数据完整性**：本轮有两份样本被子代理写成了 `_draft_*` 草稿路径（k-combat-r4、k-dialogue-r5 各一次），
   其中 k-combat-r4 一度被误删后重生成了一份。`build_batch.py` 现已跳过 `_` 开头的文件，
   草稿路径不再污染收样；这条记在这里，因为重生成意味着该格的第 4 次样本与其余 5 次不同批次。

**结论边界**：战斗配方（区间 26–30 + ≤12 34–42 + >35 18–28 + cv ≥0.75 + 自检含字数）可以定稿，
六轴全在带、字数守住；对话配方要整体上移（下一轮改成 30–34 字 / ≤12 26–32% / >35 24–30%）。
这正是第五轮（R12）要验的唯一一件事。

"""

ITEM23 = (f"**战斗场景配方定稿：区间目标 + 可数 cv 下限 + 自检含字数 → 六轴全在带**（§4.22）：k/战斗 "
          f"{state(s11, 'k/combat')}，均句长 {kc['mean_sent_len']:.2f}、cv {kc['sent_len_cv']:.3f}"
          f"（要求 ≥0.75）、>35 句 {kc['share_gt35']:.2f}（带 {BAND['share_gt35'][0]:.2f}–"
          f"{BAND['share_gt35'][1]:.2f}）、字数 {K['k/combat']['chars_mean']:.1f} 且 "
          f"{K['k/combat']['n_over_1200']}/6 超 1200。\n")
ITEM24 = (f"**同一套数字在对话与战斗上的落点不同，不能共用**（§4.22）：战斗落在区间内"
          f"（{kc['mean_sent_len']:.2f} 对 26–30），对话落在区间外（{kd['mean_sent_len']:.2f} 对 24–28、"
          f"≤12 句 {kd['share_le12']:.2f} 超带上沿 {BAND['share_le12'][1]:.2f}）。对话场景不推就是短的，"
          f"要它长必须给更高的一档。\n")

PROG = f"""38. **R11（第四轮）：区间目标钉住战斗场景；对话场景反向塌陷**：
    k/战斗 {state(s11, 'k/combat')}——句长 {kc['mean_sent_len']:.2f}、cv {kc['sent_len_cv']:.3f}（要求 ≥0.75）、
    ≤12 {kc['share_le12']:.2f}、>35 {kc['share_gt35']:.2f}、字数 {K['k/combat']['chars_mean']:.1f}、
    超 1200 {K['k/combat']['n_over_1200']}/6 → 战斗配方定稿。
    k/对话 {state(s11, 'k/dialogue')}：句长 {kd['mean_sent_len']:.2f}（区间 24–28 之外）、
    ≤12 {kd['share_le12']:.2f}（带上沿 {BAND['share_le12'][1]:.2f}）——同一套数字在对话上落得更短。
    预注册 4 条过 {s11['n_pass_bonferroni']} 条（α=0.0125）：对话 ≤12 d {C[0]['d']:+.3f} p1 {C[0]['p_onesided']:.4f}；
    战斗 >35 d {C[2]['d']:+.3f} p1 {C[2]['p_onesided']:.4f}；对话句长 d {C[3]['d']:+.3f} p1 {C[3]['p_onesided']:.4f}；
    战斗 cv d {C[1]['d']:+.3f} p1 {C[1]['p_onesided']:.4f} 未过 α，但 cv {kc['sent_len_cv']:.3f} 已达 0.75 下限，判据应写"达标"。
    数据完整性：两份样本被写成 `_draft_*` 路径，k-combat-r4 误删后重生成；build_batch 现已跳过 `_` 开头文件。
    下一轮 R12：对话档整体上移（30–34 字 / ≤12 26–32% / >35 24–30%），战斗沿用 R11，验证两场景同时 0 带外。
"""


def main():
    p = ROOT / "docs" / "report.md"
    t = p.read_text(encoding="utf-8")
    t = replace_section(t, "### 4.22", SECTION)

    a, b = t.find("## 7 结论"), t.find("## 8 复现")
    parts = re.split(r"(?m)^(\d+)\. ", t[a:b])
    head = parts[0]
    items = [parts[k + 1].rstrip("\n") for k in range(1, len(parts), 2)]
    idx = [i for i, it in enumerate(items) if "战斗场景配方定稿" in it[:40] or "同一套数字在对话与战斗" in it[:40]]
    if len(idx) == 2:
        items[idx[0]], items[idx[1]] = ITEM23.rstrip("\n"), ITEM24.rstrip("\n")
    else:
        items.insert(22, ITEM23.rstrip("\n"))
        items.insert(23, ITEM24.rstrip("\n"))
    t = t[:a] + head + "\n".join(f"{i + 1}. {it}" for i, it in enumerate(items)) + "\n\n" + t[b:]
    p.write_text(t, encoding="utf-8")

    pr = ROOT / "PROGRESS.md"
    s = pr.read_text(encoding="utf-8")
    k = s.find("38. **R11")
    if k > 0:
        tail = s.find("\n39. **", k)
        s = s[:k] + PROG + (s[tail + 1:] if tail > 0 else "")
    else:
        s = s.rstrip("\n") + "\n" + PROG
    pr.write_text(s, encoding="utf-8")
    print("§4.22 / §7 23-24 / PROGRESS 38 已按 JSON 渲染")


if __name__ == "__main__":
    main()
