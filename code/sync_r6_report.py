#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 §4.17（R6）与 §7 的两条相关结论、摘要里的 R6 分句，全部按 stats_r6.json 重新生成。

为什么需要它：R6 的 24 份样本里有 6 份被子代理重复覆盖过，每次重建 p 值都会动一点。
凡是"引用 R6 数字"的地方都必须由这个脚本从 JSON 渲染，不能手写——手写过一次就错一次。
用法：python code/stats_r6.py && python code/sync_r6_report.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "results"
r6 = json.loads((R / "stats_r6.json").read_text(encoding="utf-8"))
cells, con = r6["cells"], r6["contrasts"]
g = lambda k, ax: cells[k]["metrics"][ax]  # noqa: E731
VERDICT = {0: "过 Bonferroni，完全分离", 1: "过 Bonferroni", 2: "过 Bonferroni",
           3: "过 Bonferroni（贴线，见第 6 条）" if con[3]["p_onesided"] <= 0.0125 else "未过 Bonferroni"}


def table():
    rows = []
    for lbl, k in [("a'/对话", "a/dialogue"), ("b'/对话", "b/dialogue"),
                   ("a'/战斗", "a/combat"), ("b'/战斗", "b/combat")]:
        c = cells[k]
        rows.append(f"| {lbl} | {c['mean_distance']:.4f} | {g(k,'mean_sent_len'):.2f} | {g(k,'share_le12'):.2f} | "
                    f"{g(k,'share_gt35'):.2f} | {g(k,'quote_any_per1k'):.2f} | {c['chars_mean']:.1f} | "
                    f"{c['n_over_1200']}/6 | {len(c['outside_band'])} |")
    return "\n".join(rows)


def ctable():
    names = [("H-R6a 句长（对话）", 0), ("H-R6b ≤12 句（对话）", 1),
             ("H-R6c 句长（战斗）", 2), ("H-R6d ≤12 句（战斗）", 3)]
    return "\n".join(f"| {nm} | {con[i]['mean_a']:.3f} → {con[i]['mean_b']:.3f} | {con[i]['d']:+.3f} | "
                     f"{con[i]['p_onesided']:.4f} | {con[i]['p_twosided']:.4f} | {VERDICT[i]} |"
                     for nm, i in names)


SECTION = f"""### 4.17 R6：n=6 复现——数值句长效应当真站住，战斗场景被推到另一侧

N2 的 b 臂 n=3 就完全分离，够不上结论。这里把 a' 与 b' 都加上同一条字数硬约束（800–1200 字），
唯一差别仍是那三条数值目标，每格 6 次（共 24 份）。n=6 时穷举 6v6=924 种二分，单侧最小 p=0.00108，
Bonferroni α=0.05/4=0.0125 才第一次可达——这是全项目第一次能正经谈"过没过阈值"的批次。

| 格 | 距离 | 均句长 | ≤12 字句 | >35 字句 | 引号(any) | 字数均值 | 超 1200 | 带外轴 |
|---|---|---|---|---|---|---|---|---|
{table()}

预注册四条（单侧 p 按预注册方向，α=0.0125）：

| 对比 | 均值 | 效应量 | 单侧 p | 双侧 p | 判定 |
|---|---|---|---|---|---|
{ctable()}

四条预注册**方向全部符合，{r6["n_pass_bonferroni"]} 条过 Bonferroni**。逐条读：

1. **句长效应当真复现，两场景都是。** 对话 d {con[0]['d']:+.3f}（N2 是 +5.164）、战斗 d {con[2]['d']:+.3f}
   （N2 是 +2.906）；单侧 p {con[0]['p_onesided']:.4f}/{con[2]['p_onesided']:.4f}。效应量比 n=3 时小属正常。
2. **对话场景"降短句"复现。** ≤12 字句 {con[1]['mean_a']:.2f} → {con[1]['mean_b']:.2f}
   （d {con[1]['d']:+.3f}，p1 {con[1]['p_onesided']:.4f}）。
3. **战斗场景"降短句"这条要打折看。** {con[3]['mean_a']:.2f} → {con[3]['mean_b']:.2f}
   （d {con[3]['d']:+.3f}，p1 {con[3]['p_onesided']:.4f}）：本次过线，但它贴着 α 走，且对样本版本敏感（第 6 条）。
4. **b'/对话 再次全部指标落在体裁带内**（带外轴 0），与 §4.16 的 b/对话 一致——可复现现象。
5. **战斗场景被推到另一侧。** b'/战斗 均句长 {g('b/combat','mean_sent_len'):.2f}、>35 字句
   {g('b/combat','share_gt35'):.2f} 都已贴近作者值（26.81 / 26.51），可它把句长方差压到
   {g('b/combat','sent_len_cv'):.3f}（体裁带下缘 0.702）、≤12 字句压到 {g('b/combat','share_le12'):.2f}
   （体裁带下缘 32.83）。距离 {cells['b/combat']['mean_distance']:.4f} vs a'/战斗
   {cells['a/combat']['mean_distance']:.4f}，没有改善。同一句量化目标在本来就写长句的战斗场景里过量，
   数值目标必须分场景给。
6. **数据完整性事故（必须披露）**：本批 24 份里有 6 份被重复生成覆盖过——a-combat-r5、b-combat-r3/r4/r5、
   b-dialogue-r3/r4 各有两三个子代理写同一路径，最终落盘取决于谁最后收尾。同一个 `stats_r6.py`
   在三/四次重建上给出过不同的 H-R6d：0.0152 → 0.0216 → 0.0043 → 0.0043（α=0.0125 被跨过两次、方向相反），
   战斗句长那条也从 +1.919 漂到 {con[2]['d']:+.3f}；其余三条 p 值始终不动（0.0011/0.0022/0.0022）。
   **所以"四条全过"是最终冻结版本的结论，"战斗降短句"只有"贴线"级别的稳定性，不能当稳结论用。**
   现已在 `results_r6.json` 为每份样本记 `sha256_16` 与 `mtime`；本文件与 §7 的相关数字由
   `code/sync_r6_report.py` 从 `stats_r6.json` 渲染，避免再手写错。
7. **字数约束基本没被服从。** a'/对话 加了硬约束仍均 {cells['a/dialogue']['chars_mean']:.1f} 字、
   {cells['a/dialogue']['n_over_1200']}/6 超上限。模型对可自查的量化目标（句长 26 字左右）的服从度，
   明显高于边界约束（不超过 1200 字）。

**结论边界**：八股的句长部分现在有一个可复现、过 Bonferroni 的解法（数值目标），但 ①战斗场景会推到
"句长太齐、短句太少"那一侧；②它只解决"比体裁还碎"，不解决"像作者"——b'/对话 的 ≤12 字句
{g('b/dialogue','share_le12'):.2f} 仍在作者 27.70 之上；③战斗 ≤12 那条贴线，需要再跑一批独立样本才能定。

"""

ITEM13 = f"""**n=6 复现：数值句长目标站得住，战斗场景会被推到另一侧**（§4.17）。a' 与 b' 都加同一条字数约束，
   唯一差别是三条数值目标。四条预注册方向全部符合、{r6["n_pass_bonferroni"]} 条过 Bonferroni α=0.0125：
   对话句长 {con[0]['mean_a']:.3f} → {con[0]['mean_b']:.3f}（d {con[0]['d']:+.3f}，p1 {con[0]['p_onesided']:.4f}，
   完全分离）、对话 ≤12 句 {con[1]['mean_a']:.2f} → {con[1]['mean_b']:.2f}（d {con[1]['d']:+.3f}）、
   战斗句长 {con[2]['mean_a']:.2f} → {con[2]['mean_b']:.2f}（d {con[2]['d']:+.3f}）、战斗 ≤12 句
   {con[3]['mean_a']:.2f} → {con[3]['mean_b']:.2f}（d {con[3]['d']:+.3f}，p1 {con[3]['p_onesided']:.4f}，贴线）。
   b'/对话 再次全部指标在体裁带内。
"""
ITEM14 = f"""**同一句数值目标在战斗场景过量**（§4.17）：b'/战斗 句长与长句占比已贴近作者值，却把句长方差压到
   {g('b/combat','sent_len_cv'):.3f}（带下缘 0.702）、≤12 句压到 {g('b/combat','share_le12'):.2f}（带下缘 32.83），
   距离 {cells['b/combat']['mean_distance']:.4f} vs a' {cells['a/combat']['mean_distance']:.4f} 无改善。
   另：字数硬约束基本没被服从（a'/对话 均 {cells['a/dialogue']['chars_mean']:.1f} 字、
   {cells['a/dialogue']['n_over_1200']}/6 超 1200），可自查的量化目标比边界约束有效。
"""

ABS = (f"（七）n=6 复现批次确认了这件事：四条预注册方向全部符合、{r6['n_pass_bonferroni']} 条过 Bonferroni "
       f"α=0.0125（对话句长 d {con[0]['d']:+.3f}、p1 {con[0]['p_onesided']:.4f}；对话 ≤12 句 d {con[1]['d']:+.3f}；"
       f"战斗句长 d {con[2]['d']:+.3f}；战斗 ≤12 句 d {con[3]['d']:+.3f}、p1 {con[3]['p_onesided']:.4f} 属贴线），"
       f"且战斗场景被推到另一侧（§4.17）；")


def main():
    p = ROOT / "docs" / "report.md"
    t = p.read_text(encoding="utf-8")
    i, j = t.find("### 4.17 R6"), t.find("## 5 讨论")
    assert i > 0 and j > i
    t = t[:i] + SECTION + t[j:]

    a, b = t.find("## 7 结论"), t.find("## 8 复现")
    blk = t[a:b]
    import re as _re
    pat13 = _re.compile(r"(?ms)^13\. \*\*n=6 复现.*?(?=^14\. )")
    pat14 = _re.compile(r"(?ms)^14\. \*\*同一句数值目标.*?(?=^15\. )")
    assert pat13.search(blk) and pat14.search(blk), "§7 未找到第 13/14 条"
    blk = pat13.sub("13. " + ITEM13, blk)
    blk = pat14.sub("14. " + ITEM14, blk)
    t = t[:a] + blk + t[b:]

    old_abs_start = t.find("（七）")
    old_abs_end = t.find("（八）把句长写成三条数值目标")
    if old_abs_start > 0 and old_abs_end > old_abs_start:
        t = t[:old_abs_start] + ABS + t[old_abs_end:]
    p.write_text(t, encoding="utf-8")
    print("§4.17 / §7 两条 / 摘要 R6 分句 已按 stats_r6.json 重新渲染")


if __name__ == "__main__":
    main()
