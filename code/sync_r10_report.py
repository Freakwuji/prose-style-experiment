#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R10（第三轮）结果渲染：§4.21 + §7 第 21/22 条 + PROGRESS 37。全部由 JSON 渲染。"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from report_util import replace_section  # noqa: E402

R = ROOT / "results"
s10 = json.loads((R / "stats_r10.json").read_text(encoding="utf-8"))
s9 = json.loads((R / "stats_r9.json").read_text(encoding="utf-8"))
s8 = json.loads((R / "stats_r8.json").read_text(encoding="utf-8"))
s6 = json.loads((R / "stats_r6.json").read_text(encoding="utf-8"))
BASE = json.loads((R / "baseline.json").read_text(encoding="utf-8"))
BAND = json.loads((R / "style_space.json").read_text(encoding="utf-8"))["genre_band"]["band"]
DD = BASE["dialogue_dense"]["mu"]
K, C = s10["cells"], s10["contrasts"]
jd, jc = K["j/dialogue"]["metrics"], K["j/combat"]["metrics"]
i9 = s9["cells"]["i/dialogue"]
i9m = i9["metrics"]
GC = s8["cells"]["g/combat"]["metrics"]
ob = lambda d, k: ("、".join(d["cells"][k]["outside_band"]) or "无")  # noqa: E731


def state(d, k):
    lst = d["cells"][k]["outside_band"]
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


SECTION = f"""### 4.21 R10：自检含字数解决了距离与长度，但两个场景都推过了带的另一侧

第三轮按 §4.20 改两处：把**字数并入自检项**（超 1200 先砍再交），目标从 32/30 降到 28，
其余（对话 ≤12 27%/>35 28%，战斗 ≤12 不少于 32%、长短必须交替）不变。12 份。

| 格 | 距离 | 均句长 | cv | ≤12 字句 | >35 字句 | 字数均值 | 超 1200 | 带外轴 |
|---|---|---|---|---|---|---|---|---|
{rows([("R9 g/对话（无自检）", s9, "g/dialogue"), ("R9 i/对话（自检、目标 32）", s9, "i/dialogue"),
       ("R10 j/对话（自检、目标 28）", s10, "j/dialogue"),
       ("R9 g/战斗（无自检）", s9, "g/combat"), ("R10 j/战斗（自检、目标 28）", s10, "j/combat"),
       ("R6 a'/战斗（基线）", s6, "a/combat")])}

| 对比 | 指标 | 均值 | 效应量 | 单侧 p | 判定 |
|---|---|---|---|---|---|
| H-R10a 对话 句长（j vs R9 g） | mean_sent_len | {C[0]['mean_a']:.3f} → {C[0]['mean_b']:.3f} | {C[0]['d']:+.3f} | {C[0]['p_onesided']:.4f} | {'过' if C[0]['passes_bonferroni'] else '未过'} α={C[0]['alpha']} |
| H-R10b 战斗 句长 | mean_sent_len | {C[1]['mean_a']:.3f} → {C[1]['mean_b']:.3f} | {C[1]['d']:+.3f} | {C[1]['p_onesided']:.4f} | {'过' if C[1]['passes_bonferroni'] else '未过'} α={C[1]['alpha']}{'，完全分离' if C[1]['separated'] else ''} |
| H-R10c 战斗 句长方差 | sent_len_cv | {C[2]['mean_a']:.3f} → {C[2]['mean_b']:.3f} | {C[2]['d']:+.3f} | {C[2]['p_onesided']:.4f} | {'过' if C[2]['passes_bonferroni'] else '未过'} α={C[2]['alpha']}，方向相反 |

1. **字数这一关被自检解决了。** j/对话 {K['j/dialogue']['chars_mean']:.1f} 字、{K['j/dialogue']['n_over_1200']}/6 超 1200；
   j/战斗 {K['j/combat']['chars_mean']:.1f} 字、{K['j/combat']['n_over_1200']}/6 超 1200。对比同为自检但
   自检项不含字数的 i 臂（目标 32）：均 {i9['chars_mean']:.1f}、{i9['n_over_1200']}/6 超 1200。
   **把上限写进自查清单，比单独写一句"不超过 1200 字"有效得多。**
2. **对话距离降到历次最低 {K['j/dialogue']['mean_distance']:.4f}**（R9 i {i9['mean_distance']:.4f}、
   R6 a' {s6['cells']['a/dialogue']['mean_distance']:.4f}），但{state(s10, 'j/dialogue')}：
   ≤12 句 {jd['share_le12']:.2f} 已低于体裁带下缘 {BAND['share_le12'][0]:.2f}——**句子被写长过头了，短句太少。**
   这是"单点目标必然越过另一侧"的第一处证据。
3. **战斗同样过冲，方向是长句太多**：{state(s10, 'j/combat')}——>35 字句 {jc['share_gt35']:.2f}
   高于带上沿 {BAND['share_gt35'][1]:.2f}，cv {jc['sent_len_cv']:.3f} 贴着带下缘
   {BAND['sent_len_cv'][0]:.3f}（与 R8 的 g/战斗 {GC['sent_len_cv']:.3f} 相比，抽象要求"起伏要够"仍不如
   可数描述"有一批很短的、也要有一批很长的"）。
4. **句长与 cv 的预注册结果**：战斗句长 {C[1]['mean_a']:.2f} → {C[1]['mean_b']:.2f}
   （d {C[1]['d']:+.3f}，p1 {C[1]['p_onesided']:.4f}，完全分离）——推得动从来不难；
   战斗 cv 方向相反（p1 {C[2]['p_onesided']:.4f}）；对话句长 j 比 g 高 {C[0]['mean_b'] - C[0]['mean_a']:.2f} 字但
   p1 {C[0]['p_onesided']:.4f} 未过，按预注册不算通过。
5. **校准余量随目标下降而缩小**：说 32 落 21.5–23.4、说 30 落 26.9–27.9、说 28 落
   {jd['mean_sent_len']:.2f}（对话）/ {jc['mean_sent_len']:.2f}（战斗）。**余量不是常数**，
   这决定了"要多少写多少"做不到，只能靠区间。
6. **两个场景现在的越界侧正好相反**：对话短句太少（{jd['share_le12']:.2f} < {BAND['share_le12'][0]:.2f}）、
   战斗长句太多（{jc['share_gt35']:.2f} > {BAND['share_gt35'][1]:.2f}）。同一套点目标不可能同时贴住两侧——
   这是本轮最有用的一条方法论结论：**目标必须写成区间，而不是单点。**

**结论边界**：自检 + 目标 28 让"距离"和"字数"都到位（对话距离 {K['j/dialogue']['mean_distance']:.4f}、
两场景 0/6 超 1200），但两场景各自越过体裁带的另一侧。下一轮（R11）改成**区间目标**：
对话 ≤12 句 33–42%、>35 句 20–30%；战斗 ≤12 句 33–42%、>35 句 18–28%、cv ≥0.75，
并保留自检（含字数）。判据仍是带外轴数为主。

"""

ITEM21 = (f"**自检里带上字数，是这一项目里第一个把长度真正压住的手段**（§4.21）：两场景 0/6 超 1200"
          f"（对话 {K['j/dialogue']['chars_mean']:.1f} 字、战斗 {K['j/combat']['chars_mean']:.1f} 字），"
          f"而自检不含字数的 i 臂是 {i9['n_over_1200']}/6 超、均 {i9['chars_mean']:.1f}。\n")
ITEM22 = (f"**单点目标必然越过体裁带的另一侧**（§4.21）：R10 的对话格短句太少"
          f"（≤12 句 {jd['share_le12']:.2f} < 带下缘 {BAND['share_le12'][0]:.2f}）、战斗格长句太多"
          f"（>35 句 {jc['share_gt35']:.2f} > 带上沿 {BAND['share_gt35'][1]:.2f}）。同一批样本里两侧同时越界，"
          f"说明该给区间目标而不是单点目标。\n")

PROG = f"""37. **R10（第三轮）：自检含字数解决了距离与长度，但两场景各自越界到带的另一侧**：
    j/对话 距离 {K['j/dialogue']['mean_distance']:.4f}（历次最低）、字数 {K['j/dialogue']['chars_mean']:.1f}、
    超 1200 {K['j/dialogue']['n_over_1200']}/6，但{state(s10, 'j/dialogue')}（≤12 句 {jd['share_le12']:.2f}
    < 带下缘 {BAND['share_le12'][0]:.2f}）；
    j/战斗 句长 {jc['mean_sent_len']:.2f}（H-R10b d {C[1]['d']:+.3f} p1 {C[1]['p_onesided']:.4f} 完全分离）、
    {state(s10, 'j/combat')}（>35 句 {jc['share_gt35']:.2f} > 带上沿 {BAND['share_gt35'][1]:.2f}；cv {jc['sent_len_cv']:.3f}）。
    结论：①自检里带字数，两场景 0/6 超 1200（i 臂是 {i9['n_over_1200']}/6）——上限要写进自查清单才管用；
    ②单点目标必然推过另一侧，下轮改区间目标；③校准余量随目标下降缩小（说 32 落 21.5–23.4、
    说 30 落 26.9–27.9、说 28 落 {jd['mean_sent_len']:.2f}/{jc['mean_sent_len']:.2f}）。
    下一轮 R11：区间目标（对话 ≤12 33–42%、>35 20–30%；战斗 ≤12 33–42%、>35 18–28%、cv ≥0.75）+ 自检含字数。
"""


def main():
    p = ROOT / "docs" / "report.md"
    t = p.read_text(encoding="utf-8")
    t = replace_section(t, "### 4.21", SECTION)

    a, b = t.find("## 7 结论"), t.find("## 8 复现")
    blk = t[a:b]
    parts = re.split(r"(?m)^(\d+)\. ", blk)
    head = parts[0]
    items = [parts[k + 1].rstrip("\n") for k in range(1, len(parts), 2)]
    hit = [i for i, it in enumerate(items) if "自检里带上字数" in it[:34] or "单点目标必然" in it[:34]]
    if len(hit) == 2:
        items[hit[0]] = ITEM21.rstrip("\n")
        items[hit[1]] = ITEM22.rstrip("\n")
    else:
        items.insert(20, ITEM21.rstrip("\n"))
        items.insert(21, ITEM22.rstrip("\n"))
    t = t[:a] + head + "\n".join(f"{i + 1}. {it}" for i, it in enumerate(items)) + "\n\n" + t[b:]
    p.write_text(t, encoding="utf-8")

    pr = ROOT / "PROGRESS.md"
    s = pr.read_text(encoding="utf-8")
    k = s.find("37. **R10")
    if k > 0:
        tail = s.find("\n38. **", k)
        s = s[:k] + PROG + (s[tail + 1:] if tail > 0 else "")
    else:
        s = s.rstrip("\n") + "\n" + PROG
    pr.write_text(s, encoding="utf-8")
    print("§4.21 / §7 21-22 / PROGRESS 37 已按 JSON 渲染")


if __name__ == "__main__":
    main()
