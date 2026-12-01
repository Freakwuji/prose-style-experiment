#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R9（第二轮：g 复现 + i 自检）的结果段落渲染。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from report_util import replace_section  # noqa: E402

R = ROOT / "results"
s9 = json.loads((R / "stats_r9.json").read_text(encoding="utf-8"))
s8 = json.loads((R / "stats_r8.json").read_text(encoding="utf-8"))
s6 = json.loads((R / "stats_r6.json").read_text(encoding="utf-8"))
BASE = json.loads((R / "baseline.json").read_text(encoding="utf-8"))
DD, AD = BASE["dialogue_dense"]["mu"], BASE["action_dense"]["mu"]
BAND = json.loads((R / "style_space.json").read_text(encoding="utf-8"))["genre_band"]["band"]
C, K = s9["contrasts"], s9["cells"]


def rows(pairs):
    out = []
    for lbl, src, key in pairs:
        c = (s9 if src == 9 else s8 if src == 8 else s6)["cells"][key]
        m = c["metrics"]
        out.append(f"| {lbl} | {c['mean_distance']:.4f} | {m['mean_sent_len']:.2f} | {m['sent_len_cv']:.3f} | "
                   f"{m['share_le12']:.2f} | {m['share_gt35']:.2f} | {c['chars_mean']:.1f} | "
                   f"{c['n_over_1200']}/6 | {len(c['outside_band'])} |")
    return "\n".join(out)


def bandle(ax, v):
    lo, hi = BAND[ax]
    return "带内" if lo <= v <= hi else ("低于带下缘" if v < lo else "越带上缘")


dg8, dg9 = s8["cells"]["g/dialogue"]["metrics"], K["g/dialogue"]["metrics"]
cg8, cg9 = s8["cells"]["g/combat"]["metrics"], K["g/combat"]["metrics"]
ob = lambda k: ("、".join(s9["cells"][k]["outside_band"]) if s9["cells"][k]["outside_band"] else "无")  # noqa: E731
ob8 = lambda k: ("、".join(s8["cells"][k]["outside_band"]) if s8["cells"][k]["outside_band"] else "无")  # noqa: E731
diag_dist = {"R9 g/对话": K["g/dialogue"]["mean_distance"], "R9 i/对话": K["i/dialogue"]["mean_distance"],
             "R6 a'/对话": s6["cells"]["a/dialogue"]["mean_distance"]}
best = min(diag_dist, key=diag_dist.get)

SECTION = f"""### 4.20 R9：g 配方只"大致"复现；自检（i 臂）把对话距离压到历次最低，但边缘轴仍在跳

第二轮的安排：把 R8 的 g 提示词逐字重跑一遍（新样本，对话 6 + 战斗 6），看"两场景全轴在带"是不是真能复现；
再加一个 i 臂——同样三条目标，末尾追加"交稿前自己数一遍，不达标就改了再交"（对话 6）。共 18 份。

| 格 | 距离 | 均句长 | cv | ≤12 字句 | >35 字句 | 字数均值 | 超 1200 | 带外轴 |
|---|---|---|---|---|---|---|---|---|
{rows([("R8 g/对话（同词上一批）", 8, "g/dialogue"), ("R9 g/对话（复现）", 9, "g/dialogue"),
       ("R8 g/战斗（同词上一批）", 8, "g/combat"), ("R9 g/战斗（复现）", 9, "g/combat"),
       ("R9 i/对话（自检）", 9, "i/dialogue")])}

| 对比 | 指标 | 均值 | 效应量 | 单侧 p | 判定 |
|---|---|---|---|---|---|
| H-R9a 对话 ≤12 句 | share_le12 | {C[0]['mean_a']:.3f} → {C[0]['mean_b']:.3f} | {C[0]['d']:+.3f} | {C[0]['p_onesided']:.4f} | {'过' if C[0]['passes_bonferroni'] else '未过'} α={C[0]['alpha']} |
| H-R9b 战斗 ≤12 句 | share_le12 | {C[1]['mean_a']:.3f} → {C[1]['mean_b']:.3f} | {C[1]['d']:+.3f} | {C[1]['p_onesided']:.4f} | {'过' if C[1]['passes_bonferroni'] else '未过'} α={C[1]['alpha']}，方向相反 |
| H-R9c 自检 vs 无自检（句长） | mean_sent_len | {C[2]['mean_a']:.3f} → {C[2]['mean_b']:.3f} | {C[2]['d']:+.3f} | {C[2]['p_onesided']:.4f} | {'过' if C[2]['passes_bonferroni'] else '未过'} α={C[2]['alpha']} |

1. **"全轴在带"没有干净复现。** R8 的 g 两格带外轴都是"无"，R9 的 g/对话 变成 {ob('g/dialogue')}、
   g/战斗 变成 {ob('g/combat')}——掉出去的是最边上的指标（对话 ≤12 句 {dg9['share_le12']:.2f}，
   比带上沿 46.45 高 {dg9['share_le12'] - 46.45:+.2f}），句长与 cv 这条主轴仍然稳
   （{dg9['mean_sent_len']:.2f} / {cg9['mean_sent_len']:.2f}；cv {dg9['sent_len_cv']:.3f} / {cg9['sent_len_cv']:.3f}）。
   结论口径应该是"核心三轴可复现、边缘轴会抖"，不是"配方能稳定落在带内"。
2. **批间漂移这次很小。** 同提示词，对话句长 {dg8['mean_sent_len']:.2f} → {dg9['mean_sent_len']:.2f}（差
   {abs(dg9['mean_sent_len'] - dg8['mean_sent_len']):.2f}）、战斗 {cg8['mean_sent_len']:.2f} →
   {cg9['mean_sent_len']:.2f}（差 {abs(cg9['mean_sent_len'] - cg8['mean_sent_len']):.2f}）。对比 R6 那一批的 5.9 字，
   **目标写高之后落点反而更可预测**——这支持"写高"不只是有效，还是更稳的做法。
3. **对话距离的历次最优是这一轮的 {"i/对话" if best.startswith("R9 i") else "对照"}。** 三个格子对比：
   R9 i/对话 {diag_dist['R9 i/对话']:.4f}、R9 g/对话 {diag_dist['R9 g/对话']:.4f}、
   R6 a'/对话 {diag_dist['R6 a\'/对话']:.4f}。自检把句长从 {dg9['mean_sent_len']:.2f} 推到
   {K['i/dialogue']['metrics']['mean_sent_len']:.2f}（H-R9c p1 {C[2]['p_onesided']:.4f}，n=6 只够看方向），
   代价是带外轴变 {ob('i/dialogue')}、字数 {K['i/dialogue']['chars_mean']:.1f}、
   超 1200 的 {K['i/dialogue']['n_over_1200']}/6。**自检这只手能把分布推进带，但会把别的轴顶出去。**
4. **H-R9b 方向相反是提示词本身的意思，不是失败。** 战斗目标写的是"≤12 字句不少于 30%"，基线 a' 是
   {C[1]['mean_a']:.2f}，g9 的 {C[1]['mean_b']:.2f} 是**按要求保住短句**。这条对比不该按"下降"预注册，
   是本轮设计的一处口径错误，记在这里不掩盖。
5. **判据必须二选一了。** 这一轮出现三格互有胜负：g/战斗 距离更好但带外 {ob('g/combat')}；
   i/对话 距离最好但带外 {ob('i/dialogue')}。§4.21 起统一改用**"带外轴数为主、复合距离为辅"**：
   先要求六轴全在带，再比距离；否则"像作者"这件事永远可以挑一个对自己有利的尺子说。

**结论边界**：g 配方在独立样本上部分复现（主轴稳、边缘轴抖），批间漂移降到 2 字以内；
自检（i）把对话距离推到历次最低，但以边缘轴与字数为代价。下一轮（R10）据此把自检项扩成
"句长 + 字数一起查"、目标略降，并以带外轴数为主判据。

"""


def main():
    p = ROOT / "docs" / "report.md"
    t = p.read_text(encoding="utf-8")
    t = replace_section(t, "### 4.20", SECTION)
    p.write_text(t, encoding="utf-8")
    print("§4.20 已渲染")


if __name__ == "__main__":
    main()
