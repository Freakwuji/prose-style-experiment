#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R6b / R7 的结果段落、结论条目、摘要分句、PROGRESS 条目，全部由 JSON 渲染。

用法：python code/build_batch.py r6b r7 && python code/stats_batch.py r6b r7 && python code/sync_r6b_r7_report.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "results"
b6 = json.loads((R / "stats_r6b.json").read_text(encoding="utf-8"))
r7 = json.loads((R / "stats_r7.json").read_text(encoding="utf-8"))
r6 = json.loads((R / "stats_r6.json").read_text(encoding="utf-8"))
BASE = json.loads((R / "baseline.json").read_text(encoding="utf-8"))
DD, AD = BASE["dialogue_dense"]["mu"], BASE["action_dense"]["mu"]


def cells_rows(d, pairs):
    out = []
    for lbl, k in pairs:
        c = d["cells"][k]
        m = c["metrics"]
        out.append(f"| {lbl} | {c['mean_distance']:.4f} | {m['mean_sent_len']:.2f} | {m['sent_len_cv']:.3f} | "
                   f"{m['share_le12']:.2f} | {m['share_gt35']:.2f} | {c['chars_mean']:.1f} | "
                   f"{c['n_over_1200']}/6 | {len(c['outside_band'])} |")
    return "\n".join(out)


def con_rows(d, names):
    out = []
    for c, nm in zip(d["contrasts"], names):
        verdict = "过" if c["passes_bonferroni"] else "未过"
        extra = "，完全分离" if c["separated"] else ""
        if not c["direction_ok"]:
            extra += "，方向相反"
        out.append(f"| {nm} | {c['metric']} | {c['mean_a']:.3f} → {c['mean_b']:.3f} | {c['d']:+.3f} | "
                   f"{c['p_onesided']:.4f} | {verdict} α={c['alpha']}{extra} |")
    return "\n".join(out)


c6, c7 = b6["contrasts"], r7["contrasts"]
c6c, c7c = b6["cells"], r7["cells"]
r6b_c = r6["cells"]["b/combat"]

SECTION = f"""### 4.18 R6b + R7：短句削减真复现了，但同一句目标在战斗场景的幅度不稳；分场景"温和目标"没推动

两批合起来回答 §4.17 留下的两个问题。R6b 是战斗场景的**独立新样本**（12 份，a'/b' 各 6，
提示词与 R6 逐字相同），专门判定 R6 里贴线的 H-R6d。R7 是新的 f 臂：**按场景给作者实测值当目标**
（对话用作者对白密集段 22.35 字/≤12 38%/≥35 20%，战斗用动作密集段 26.26 字/≤12 31%/≥35 26%，
外加"长短句一路交替"），对照复用 R6 的 a'（同提示词，非同批随机化）。

| 格 | 距离 | 均句长 | 句长 cv | ≤12 字句 | >35 字句 | 字数均值 | 超 1200 | 带外轴 |
|---|---|---|---|---|---|---|---|---|
**R6b（战斗）**
{cells_rows(b6, [("a'/战斗", "a/combat"), ("b'/战斗", "b/combat")])}
**R7（f 臂 = 分场景目标）**
{cells_rows(r7, [("a'/对话（复用 R6）", "a/dialogue"), ("f/对话", "f/dialogue"), ("a'/战斗（复用 R6）", "a/combat"), ("f/战斗", "f/combat")])}

| 对比 | 指标 | 均值 | 效应量 | 单侧 p | 判定 |
|---|---|---|---|---|---|
**R6b（α=0.05/3=0.0167）**
{con_rows(b6, ["H-R6b1 句长", "H-R6b2 ≤12 句", "H-R6b3 句长方差"])}
**R7（α=0.05/3=0.0167）**
{con_rows(r7, ["H-R7a 对话 ≤12 句", "H-R7b 战斗 句长方差", "H-R7c 战斗 ≤12 句"])}

1. **短句削减复现了。** R6b 战斗 ≤12 句 {c6[1]['mean_a']:.2f} → {c6[1]['mean_b']:.2f}（d {c6[1]['d']:+.3f}，
   p1 {c6[1]['p_onesided']:.4f}），句长 {c6[0]['mean_a']:.2f} → {c6[0]['mean_b']:.2f}
   （d {c6[0]['d']:+.3f}，p1 {c6[0]['p_onesided']:.4f}）——两条都过 α=0.0167，方向与 R6 一致。
   §4.17 那条"贴线、可能翻车"的结论，在独立样本上站住了：**削短句这个效应是真的**。
2. **但幅度极不稳。** 同一份提示词（"均句长 26 字左右"），R6 的 b'/战斗 均值 {r6b_c['metrics']['mean_sent_len']:.2f}，
   R6b 的 b'/战斗 {c6c['b/combat']['metrics']['mean_sent_len']:.2f}——两批差了
   {c6c['b/combat']['metrics']['mean_sent_len'] - r6b_c['metrics']['mean_sent_len']:.1f} 字。
   方向可信，具体落点不可信；任何"给个数字就能落到位"的说法都过头了。
3. **"推过头"也复现了，而且更明显。** R6b 的 b'/战斗 四条轴同时出带（句长
   {c6c['b/combat']['metrics']['mean_sent_len']:.2f} > 作者动作密集段 {AD['mean_sent_len']:.2f}；>35 字句
   {c6c['b/combat']['metrics']['share_gt35']:.2f} ≫ {AD['share_gt35']:.2f}；cv
   {c6c['b/combat']['metrics']['sent_len_cv']:.3f} < 带下缘；≤12 句
   {c6c['b/combat']['metrics']['share_le12']:.2f} < {AD['share_le12']:.2f}），距离
   {c6c['b/combat']['mean_distance']:.4f} 反而比 a'/战斗 {c6c['a/combat']['mean_distance']:.4f} 略差。
   "句长够了"和"文风像了"是两件事，这一格是全书最干净的证据。
4. **句长方差被压平，方向对但没过阈值。** H-R6b3：cv {c6[2]['mean_a']:.3f} → {c6[2]['mean_b']:.3f}
   （d {c6[2]['d']:+.3f}，p1 {c6[2]['p_onesided']:.4f} > α=0.0167）。6v6 的最小可达单侧 p 是 0.00108，
   这里 p≈0.05 意味着方向一致但样本量不够——得靠更大 n，不能靠再改提示词。
5. **R7 的"温和分场景目标"完全没推动。** 三条预注册 {r7['n_pass_bonferroni']}/3：
   对话 ≤12 句 {c7[0]['mean_a']:.2f} → {c7[0]['mean_b']:.2f}（d {c7[0]['d']:+.3f}，p1 {c7[0]['p_onesided']:.4f}）；
   战斗 cv {c7[1]['mean_a']:.3f} → {c7[1]['mean_b']:.3f}（p1 {c7[1]['p_onesided']:.4f}）；
   战斗 ≤12 句 {c7[2]['mean_a']:.2f} → {c7[2]['mean_b']:.2f}（p1 {c7[2]['p_onesided']:.4f}，方向相反）。
6. **原因指向"目标值必须设得比想要的更高"。** 模型系统性欠冲：说 26 字（R6 b'/对话）落到
   {r6['cells']['b/dialogue']['metrics']['mean_sent_len']:.2f}（欠 5 字多）；说 22 字（R7 f/对话）落到
   {c7c['f/dialogue']['metrics']['mean_sent_len']:.2f}（欠 6 字多）。f 臂的目标只比 a' 现状高一点，
   欠冲之后等于没动。**有效做法是把目标写高，而不是把目标写得贴近作者值。**
7. **f/战斗 反而是"全轴在带"的一格**（带外轴 0，距离 {c7c['f/combat']['mean_distance']:.4f} vs
   a' {c7c['a/combat']['mean_distance']:.4f}）。它没把战斗写坏，只是也没推动——说明"温和目标"是个安全的
   不做功设定，不是改进方向。
8. **字数约束这批反而都守住了。** R6b 两格 0/6 超 1200；R7 只有 f/对话 1/6 超（a'/对话 是 3/6）。
   上限约束在更短的目标下被遵守，说明之前的超限不是"不听"，是"目标本身要求写长"。

**结论边界**：削短句、拉长句这两个方向现在有 R6 + R6b 两批独立样本支持（n=6/格，α=0.0125/0.0167），
可以写进"可用干预"；但 ①幅度不稳（同提示词两批差 5.9 字）；②战斗场景极易过冲，过冲时距离指标反而变差；
③句长方差被压平只有方向证据（p≈0.05）；④"贴近作者实测值的温和目标"无效，有效的是偏高的目标值；
⑤R7 的对照是复用 R6 的 a'，非同批随机化，这条对比的证据等级低于 R6b。

"""

ITEM15 = f"""**数值句长目标在独立样本上复现，但幅度不稳、战斗场景易过冲**（§4.18）：R6b（战斗新样本 12 份）
   句长 {c6[0]['mean_a']:.2f} → {c6[0]['mean_b']:.2f}（p1 {c6[0]['p_onesided']:.4f}）、≤12 句
   {c6[1]['mean_a']:.2f} → {c6[1]['mean_b']:.2f}（p1 {c6[1]['p_onesided']:.4f}），两条过 α=0.0167；
   但同一提示词两批均值 {r6b_c['metrics']['mean_sent_len']:.2f} vs {c6c['b/combat']['metrics']['mean_sent_len']:.2f}，
   且后者四轴出带、距离 {c6c['b/combat']['mean_distance']:.4f} 反比不给目标的
   {c6c['a/combat']['mean_distance']:.4f} 差。
"""
ITEM16 = f"""**把目标写成作者实测值（更温和）等于不做功**（§4.18）：R7 f 臂三条预注册 {r7['n_pass_bonferroni']}/3，
   战斗 ≤12 句方向还相反。模型系统性欠冲——说 26 字落到 {r6['cells']['b/dialogue']['metrics']['mean_sent_len']:.2f}，
   说 22 字落到 {c7c['f/dialogue']['metrics']['mean_sent_len']:.2f}。有效做法是把目标写高，不是写准。
"""

ABS = (f"（八）两批补测给出机制边界：削短句/拉长句在独立样本上复现（战斗 ≤12 句 "
       f"{c6[1]['mean_a']:.2f} → {c6[1]['mean_b']:.2f}，p1 {c6[1]['p_onesided']:.4f}），但同一提示词两批均值差 "
       f"{c6c['b/combat']['metrics']['mean_sent_len'] - r6b_c['metrics']['mean_sent_len']:.1f} 字，战斗场景四轴出带、"
       f"距离反变差；把目标改成贴近作者实测值的温和版则完全不做功（3 条预注册 0 过），"
       f"因为模型对数值目标系统性欠冲约 5–6 字（§4.18）。")

PROG = f"""34. **R6b + R7：短句削减独立复现；目标值写"准"不如写"高"**：
    R6b（战斗独立新样本 12 份，a'/b' 各 6，提示词与 R6 逐字同）：句长 {c6[0]['mean_a']:.2f} → {c6[0]['mean_b']:.2f}
    （d {c6[0]['d']:+.3f}，p1 {c6[0]['p_onesided']:.4f}）、≤12 句 {c6[1]['mean_a']:.2f} → {c6[1]['mean_b']:.2f}
    （d {c6[1]['d']:+.3f}，p1 {c6[1]['p_onesided']:.4f}）两条过 α=0.0167；cv {c6[2]['mean_a']:.3f} → {c6[2]['mean_b']:.3f}
    （p1 {c6[2]['p_onesided']:.4f} 未过，方向一致）。§4.17 贴线那条在独立样本上站住，说明削短句是真的。
    **但幅度极不稳**：同一提示词，"26 字左右"，R6 的 b'/战斗 落 {r6b_c['metrics']['mean_sent_len']:.2f}、R6b 落
    {c6c['b/combat']['metrics']['mean_sent_len']:.2f}，差 5.9 字；且 R6b 的 b'/战斗 四轴出带（句长/长句超作者、cv/≤12 低于带），
    距离 {c6c['b/combat']['mean_distance']:.4f} 反比 a'/战斗 {c6c['a/combat']['mean_distance']:.4f} 差——"句长对了但文风更远"。
    R7（f 臂=按场景给作者实测值：对话 22.35/38%/20%、战斗 26.26/31%/26%+长短交替）**0/3 过**：对话 ≤12
    {c7[0]['mean_a']:.2f} → {c7[0]['mean_b']:.2f}（p1 {c7[0]['p_onesided']:.4f}）、战斗 cv {c7[1]['mean_a']:.3f} → {c7[1]['mean_b']:.3f}
    （p1 {c7[1]['p_onesided']:.4f}）、战斗 ≤12 {c7[2]['mean_a']:.2f} → {c7[2]['mean_b']:.2f}（方向相反）。
    机制：模型对数值目标系统性欠冲——说 26 字落到 {r6['cells']['b/dialogue']['metrics']['mean_sent_len']:.2f}，
    说 22 字落到 {c7c['f/dialogue']['metrics']['mean_sent_len']:.2f}（欠 5–6 字），所以"温和目标"欠冲后等于没动。
    结论：目标值要写高；战斗场景的目标必须同时约束 cv（否则压平）；f/战斗 全轴在带（距离 {c7c['f/combat']['mean_distance']:.4f}）说明温和版安全但不做功。
    注意 R7 对照复用 R6 的 a'，非同批随机化，证据等级低于 R6b。
"""


def main():
    p = ROOT / "docs" / "report.md"
    t = p.read_text(encoding="utf-8")
    i, j = t.find("### 4.18"), t.find("## 5 讨论")
    assert j > 0
    if i < 0:
        t = t[:j] + SECTION + t[j:]
    else:
        t = t[:i] + SECTION + t[j:]

    a, b = t.find("## 7 结论"), t.find("## 8 复现")
    blk = t[a:b]
    import re
    pat15 = re.compile(r"(?ms)^15\. \*\*n=6 复现：.*?(?=^16\. )")
    pat16 = re.compile(r"(?ms)^16\. \*\*同一句数值目标.*?(?=^17\. )")
    if pat15.search(blk):
        blk = pat15.sub("15. " + ITEM15, blk)
        blk = pat16.sub("16. " + ITEM16, blk)
    else:
        pat15b = re.compile(r"(?ms)^15\. .*?(?=^16\. )")
        pat16b = re.compile(r"(?ms)^16\. .*?(?=^17\. )")
        blk = pat15b.sub("15. " + ITEM15, blk, count=1)
        blk = pat16b.sub("16. " + ITEM16, blk, count=1)
    t = t[:a] + blk + t[b:]

    s0, s1 = t.find("（八）"), t.find("（九）")
    if s0 > 0 and s1 > s0:
        t = t[:s0] + ABS + t[s1:]
    p.write_text(t, encoding="utf-8")

    pr = ROOT / "PROGRESS.md"
    s = pr.read_text(encoding="utf-8")
    k = s.find("34. **R6b + R7")
    if k > 0:
        tail = s.find("\n35. **", k)
        s = s[:k] + PROG + (s[tail + 1:] if tail > 0 else "")
    else:
        s = s.rstrip("\n") + "\n" + PROG
    pr.write_text(s, encoding="utf-8")
    print("§4.18 / §7 第 15-16 条 / 摘要（八）/ PROGRESS 34 已渲染")


if __name__ == "__main__":
    main()
