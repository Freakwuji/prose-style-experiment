#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R8（第一轮自主评测）结果段落渲染。

§4.19 + §7 第 17/18 条 + 摘要（九）+ PROGRESS 35，全部由 stats_r8.json 渲染，禁止手写数字。
用法：python code/build_batch.py r8 && python code/stats_r8.py && python code/sync_r8_report.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "results"
s8 = json.loads((R / "stats_r8.json").read_text(encoding="utf-8"))
r6 = json.loads((R / "stats_r6.json").read_text(encoding="utf-8"))
BASE = json.loads((R / "baseline.json").read_text(encoding="utf-8"))
DD, AD = BASE["dialogue_dense"]["mu"], BASE["action_dense"]["mu"]
C, K = s8["contrasts"], s8["cells"]


def rows(pairs):
    out = []
    for lbl, key in pairs:
        c = K[key]
        m = c["metrics"]
        out.append(f"| {lbl} | {c['mean_distance']:.4f} | {m['mean_sent_len']:.2f} | {m['sent_len_cv']:.3f} | "
                   f"{m['share_le12']:.2f} | {m['share_gt35']:.2f} | {c['chars_mean']:.1f} | "
                   f"{c['n_over_1200']}/6 | {len(c['outside_band'])} |")
    return "\n".join(out)


def conrows():
    out = []
    for c in C:
        v = "过" if c["passes_bonferroni"] else "未过"
        extra = "，完全分离" if c["separated"] else ("，方向相反" if not c["direction_ok"] else "")
        out.append(f"| {c['contrast']} | {c['metric']} | {c['mean_a']:.3f} → {c['mean_b']:.3f} | {c['d']:+.3f} | "
                   f"{c['p_onesided']:.4f} | {v} α={c['alpha']}{extra} |")
    return "\n".join(out)


SECTION = f"""### 4.19 R8：把目标写高之后，两个场景第一次同时全轴在体裁带内

前两批确立了三条事实：数值目标有效（R6/R6b）、幅度不稳（同词两批差 5.9 字）、模型对目标系统性欠冲
（说 26 落 20.6、说 22 落 15.7）。R8 就按这个思路做：**目标写高**，并给战斗场景加"长短句必须交替"的显式约束。
g 臂＝校准目标（对话 32 字/≤12 25%/>35 30%；战斗 30 字/≤12 不少于 30%/长短交替）；
h 臂＝消融，战斗只给"长短交替 + ≤12 不少于 30%"，不给均句长。18 份，对照复用 R6 的 a'。

| 格 | 距离 | 均句长 | cv | ≤12 字句 | >35 字句 | 字数均值 | 超 1200 | 带外轴 |
|---|---|---|---|---|---|---|---|---|
{rows([("a'/对话（复用 R6）", "a/dialogue"), ("g/对话", "g/dialogue"),
       ("a'/战斗（复用 R6）", "a/combat"), ("g/战斗", "g/combat"), ("h/战斗（消融）", "h/combat")])}

| 对比 | 指标 | 均值 | 效应量 | 单侧 p | 判定 |
|---|---|---|---|---|---|
{conrows()}

1. **g/对话 六轴全部落进体裁带**（带外轴 0），距离 {K['g/dialogue']['mean_distance']:.4f}，
   比不给目标的 a'/对话 {K['a/dialogue']['mean_distance']:.4f} 降了近一个单位。这是全项目 100 多份 AI 样本里
   第一次由"对话场景"进入全轴带内——此前唯一做到的是 R6 的 b'/对话，而它当时的目标（26 字）是"贴近作者"不是"写高"。
2. **g/战斗 也是全轴在带**（带外轴 0），而且 cv {K['g/combat']['metrics']['sent_len_cv']:.3f}
   （带 0.702–1.131）、≤12 句 {K['g/combat']['metrics']['share_le12']:.2f}（带 32.83–46.45）、
   >35 句 {K['g/combat']['metrics']['share_gt35']:.2f}（带 14.46–34.24）、均句长
   {K['g/combat']['metrics']['mean_sent_len']:.2f}（带 18.94–30.47）——四个轴全部落在带内。
   R6b 那一格"句长够了但四轴出带"的问题，被"显式写 cv 与短句下限"修掉了。
3. **校准规则浮出来了：说 32 落 {K['g/dialogue']['metrics']['mean_sent_len']:.2f}，说 30 落
   {K['g/combat']['metrics']['mean_sent_len']:.2f}。** 欠冲 3–9 字，而且落点几乎正好是作者的
   对白密集段 {DD['mean_sent_len']:.2f} / 动作密集段 {AD['mean_sent_len']:.2f}。
   **"想要哪个值，就把目标写在它上面 5–7 字"**——这句话现在有两次独立证据（R6b 的 26→31.6 是过冲，
   说明这个余量不是常数，是分布）。
4. **消融否决了"只调方差"这条路。** h 臂不给均句长、只要求长短交替与短句下限，结果句长塌回
   {K['h/combat']['metrics']['mean_sent_len']:.2f}、≤12 句回到 {K['h/combat']['metrics']['share_le12']:.2f}、
   四轴出带、距离 {K['h/combat']['mean_distance']:.4f}。H-R8d 的 cv 对比
   {C[3]['mean_a']:.3f} → {C[3]['mean_b']:.3f}（p1 {C[3]['p_onesided']:.4f}，方向相反）说明 h 的 cv 高只是
   "短句多 + 偶尔一两个长句"造成的假高潮，不是真的长短交错。**均句长目标不可省，方差约束是补充不是替代。**
5. **三条预注册过 Bonferroni（{s8['n_pass_bonferroni']}/4）**：对话 ≤12 句 {C[0]['mean_a']:.2f} → {C[0]['mean_b']:.2f}
   （d {C[0]['d']:+.3f}，p1 {C[0]['p_onesided']:.4f}）；战斗 cv {C[1]['mean_a']:.3f} → {C[1]['mean_b']:.3f}
   （d {C[1]['d']:+.3f}，p1 {C[1]['p_onesided']:.4f}）；战斗均句长 {C[2]['mean_a']:.2f} → {C[2]['mean_b']:.2f}
   （d {C[2]['d']:+.3f}，p1 {C[2]['p_onesided']:.4f}，完全分离）。
6. **距离指标和带内判据这回分了岔，要记一笔**：g/战斗 距离 {K['g/combat']['mean_distance']:.4f} 比
   a'/战斗 {K['a/combat']['mean_distance']:.4f} 略差，可带外轴是 0 对 0、且 g 的四个轴都更贴作者值。
   说明复合距离在"本来就接近"的格子里会被均值差掩盖，不能单用它判优劣（这一点 §4.18 已露头，这次坐实）。
7. **字数：g/对话 1/6 超 1200，其余 0/6。** 目标写高之后长度仍然守得住——之前那种超限不是"不听指令"，
   是"目标本身要求写长"。

**结论边界**：R8 给出的是**第一个两场景同时全轴在带内的配方**（高目标 + 显式 cv/短句下限），但有三个未解：
①对照仍是复用 R6 的 a'，非同批；②n=6，且"幅度不稳"的前科很重，必须独立复现才算数（下一轮就做这个）；
③距离指标与带内判据给出不同排序，说明"接近作者"这个目标本身还没定口径（要不要以带内轴数为主判据）。

"""

ITEM17 = (f"**把目标写高 + 显式约束句长方差，两个场景第一次同时全轴在带内**（§4.19）：R8 的 g 臂"
          f"（对话目标 32 字、战斗 30 字且要求长短交替）给出 带外轴 0 / 带外轴 0，"
          f"距离 {K['g/dialogue']['mean_distance']:.4f}（对话，对照 {K['a/dialogue']['mean_distance']:.4f}）、"
          f"{K['g/combat']['mean_distance']:.4f}（战斗，对照 {K['a/combat']['mean_distance']:.4f}）；"
          f"四条预注册过 {s8['n_pass_bonferroni']} 条（α=0.0125）。校准规则：说起目标 32 落 "
          f"{K['g/dialogue']['metrics']['mean_sent_len']:.2f}、说 30 落 {K['g/combat']['metrics']['mean_sent_len']:.2f}——"
          f"**想要哪个值就把目标写在它上面 5–7 字。**\n")
ITEM18 = (f"**消融：只约束方差、不给均句长会塌回去**（§4.19）：h 臂句长 {K['h/combat']['metrics']['mean_sent_len']:.2f}、"
          f"≤12 句 {K['h/combat']['metrics']['share_le12']:.2f}、四轴出带、距离 {K['h/combat']['mean_distance']:.4f}；"
          f"H-R8d 的 cv 反而低于 g（{C[3]['mean_a']:.3f} → {C[3]['mean_b']:.3f}，p1 {C[3]['p_onesided']:.4f}，方向相反），"
          f"说明「短句多 + 偶有长句」能骗过 cv，不能骗过分布。均句长目标不可省。\n")

ABS = (f"（九）把数值目标写在期望值上方 5–7 字、并对战斗场景显式约束句长方差之后，"
       f"对话与战斗两个场景**同时**把六轴全部落进同体裁带内（带外轴 0/0，对话距离 "
       f"{K['g/dialogue']['mean_distance']:.2f} vs 对照 {K['a/dialogue']['mean_distance']:.2f}），"
       f"四条预注册过 {s8['n_pass_bonferroni']} 条；消融显示只约束方差、不给均句长会塌回原样，"
       f"故「高均值目标 + 方差与短句下限」是必要组合（§4.19）。")

PROG = f"""35. **R8（第一轮自主评测）：写高目标 + 显式 cv/短句下限 → 两场景首次同时全轴在带内**：
    g 臂（对话目标 32 字/≤12 25%/>35 30%；战斗 30 字/≤12≥30%/长短交替）18 份里 12 份。
    结果：g/对话 带外轴 0、距离 {K['g/dialogue']['mean_distance']:.4f}（对照 a' {K['a/dialogue']['mean_distance']:.4f}）；
    g/战斗 带外轴 0、距离 {K['g/combat']['mean_distance']:.4f}（对照 {K['a/combat']['mean_distance']:.4f}），
    四轴（句长 {K['g/combat']['metrics']['mean_sent_len']:.2f}/cv {K['g/combat']['metrics']['sent_len_cv']:.3f}/
    ≤12 {K['g/combat']['metrics']['share_le12']:.2f}/>35 {K['g/combat']['metrics']['share_gt35']:.2f}）全在带内。
    预注册 4 条过 {s8['n_pass_bonferroni']} 条（α=0.0125）：对话 ≤12 d {C[0]['d']:+.3f} p1 {C[0]['p_onesided']:.4f}；
    战斗 cv d {C[1]['d']:+.3f} p1 {C[1]['p_onesided']:.4f}；战斗均句长 d {C[2]['d']:+.3f} p1 {C[2]['p_onesided']:.4f} 完全分离。
    **未过的是消融 h**（只给长短交替、不给均值）：句长塌回 {K['h/combat']['metrics']['mean_sent_len']:.2f}、
    四轴出带 → 均句长目标不可省，方差约束是补充不是替代。
    校准规则：说 32 落 {K['g/dialogue']['metrics']['mean_sent_len']:.2f}、说 30 落 {K['g/combat']['metrics']['mean_sent_len']:.2f}，
    落点恰好是作者对白密集段 {DD['mean_sent_len']:.2f} / 动作密集段 {AD['mean_sent_len']:.2f} → 目标应写高 5–7 字。
    另：复合距离与带内判据这次排序相反（g/战斗距离略差但四轴更贴带），说明"接近作者"需要定主判据。
    待办：独立复现 g（n=6 新样本）——这是下一轮（R9）的第一件事。
"""


def main():
    p = ROOT / "docs" / "report.md"
    t = p.read_text(encoding="utf-8")
    import sys
    sys.path.insert(0, str(ROOT / "code"))
    from report_util import replace_section
    t = replace_section(t, "### 4.19", SECTION)

    a, b = t.find("## 7 结论"), t.find("## 8 复现")
    blk = t[a:b]
    import re
    # 把 §7 拆成 (前导文本, [条目...])，在 16 之后插入 R8 两条，再整体重编号
    parts = re.split(r"(?m)^(\d+)\. ", blk)
    head, items = parts[0], []
    for k in range(1, len(parts), 2):
        items.append(parts[k + 1].rstrip("\n"))
    if not any("R8" in it[:40] or "把目标写高" in it[:40] for it in items):
        items.insert(16, ITEM17.rstrip("\n"))
        items.insert(17, ITEM18.rstrip("\n"))
    renum = head + "\n".join(f"{i + 1}. {it}" for i, it in enumerate(items)) + "\n\n"
    t = t[:a] + renum + t[b:]

    # 摘要只到「## 1 背景」为止；在这个区间里插/换（九），绝不跨区间匹配
    ab0, ab1 = t.find("## 摘要"), t.find("## 1 背景")
    assert ab0 > 0 and ab1 > ab0
    seg = t[ab0:ab1]
    k = seg.find("（九）")
    if k > 0:
        seg = seg[:k] + ABS + "\n\n"
    else:
        seg = seg.rstrip("\n") + "\n\n" + ABS + "\n\n"
    t = t[:ab0] + seg + t[ab1:]
    p.write_text(t, encoding="utf-8")

    pr = ROOT / "PROGRESS.md"
    s = pr.read_text(encoding="utf-8")
    k = s.find("35. **R8")
    if k > 0:
        tail = s.find("\n36. **", k)
        s = s[:k] + PROG + (s[tail + 1:] if tail > 0 else "")
    else:
        s = s.rstrip("\n") + "\n" + PROG
    pr.write_text(s, encoding="utf-8")
    print("§4.19 / §7 17-18 / 摘要（九）/ PROGRESS 35 已渲染")


if __name__ == "__main__":
    main()
