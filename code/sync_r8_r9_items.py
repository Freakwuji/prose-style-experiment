#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 §7 第 17–20 条与 PROGRESS 35/36 按当前 JSON 重渲染。

为什么单独一个脚本：§7 条目是散文，sync_r8/sync_r9 只在"第一次插入"时写一次，
之后样本再被覆盖、数值一变就会留旧数字（evidence_check 会抓到）。这里按开头短语定位并整体替换。
用法：python code/build_batch.py r8 r9 && python code/stats_r8.py && python code/stats_r9.py
      && python code/sync_r8_report.py && python code/sync_r9_report.py && python code/sync_r8_r9_items.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "results"
s6 = json.loads((R / "stats_r6.json").read_text(encoding="utf-8"))
s8 = json.loads((R / "stats_r8.json").read_text(encoding="utf-8"))
s9 = json.loads((R / "stats_r9.json").read_text(encoding="utf-8"))
BASE = json.loads((R / "baseline.json").read_text(encoding="utf-8"))
DD, AD = BASE["dialogue_dense"]["mu"], BASE["action_dense"]["mu"]

K8, C8 = s8["cells"], s8["contrasts"]
K9, C9 = s9["cells"], s9["contrasts"]
dg8, cg8 = K8["g/dialogue"]["metrics"], K8["g/combat"]["metrics"]
dg9, cg9 = K9["g/dialogue"]["metrics"], K9["g/combat"]["metrics"]
di = K9["i/dialogue"]["metrics"]
hc = K8["h/combat"]["metrics"]
drift_d = abs(dg9["mean_sent_len"] - dg8["mean_sent_len"])
drift_c = abs(cg9["mean_sent_len"] - cg8["mean_sent_len"])
ob9 = lambda k: ("、".join(K9[k]["outside_band"]) or "无")  # noqa: E731

ITEMS = {
    "把目标写高": (
        f"**把目标写高 + 显式约束句长方差，两个场景第一次同时全轴在带内**（§4.19）：R8 的 g 臂"
        f"（对话目标 32 字、战斗 30 字且要求长短交替）带外轴 0 / 0，距离 "
        f"{K8['g/dialogue']['mean_distance']:.4f}（对话，对照 {K8['a/dialogue']['mean_distance']:.4f}）、"
        f"{K8['g/combat']['mean_distance']:.4f}（战斗，对照 {K8['a/combat']['mean_distance']:.4f}）；"
        f"四条预注册过 {s8['n_pass_bonferroni']} 条（α=0.0125）。校准规则：说 32 落 {dg8['mean_sent_len']:.2f}、"
        f"说 30 落 {cg8['mean_sent_len']:.2f}——**想要哪个值就把目标写在它上面 5–7 字。**\n"),
    "消融：只约束方差": (
        f"**消融：只约束方差、不给均句长会塌回去**（§4.19）：h 臂句长 {hc['mean_sent_len']:.2f}、"
        f"≤12 句 {hc['share_le12']:.2f}、{len(K8['h/combat']['outside_band'])} 轴出带、距离 "
        f"{K8['h/combat']['mean_distance']:.4f}；H-R8d 的 cv 反而低于 g（{C8[3]['mean_a']:.3f} → "
        f"{C8[3]['mean_b']:.3f}，p1 {C8[3]['p_onesided']:.4f}，方向相反），说明「短句多 + 偶有长句」"
        f"能骗过 cv，不能骗过分布。均句长目标不可省。\n"),
    "g 配方只部分复现": (
        f"**g 配方只部分复现：主轴稳、边缘轴抖，但批间漂移从 5.9 字降到 {drift_d:.2f}/{drift_c:.2f} 字**（§4.20）："
        f"同提示词重跑（新样本），对话句长 {dg8['mean_sent_len']:.2f} → {dg9['mean_sent_len']:.2f}、战斗 "
        f"{cg8['mean_sent_len']:.2f} → {cg9['mean_sent_len']:.2f}；但带外轴从「无」变成 {ob9('g/dialogue')} / "
        f"{ob9('g/combat')}。口径应是「核心三轴可复现、边缘轴会抖」，不是「配方能稳定落在带内」。\n"),
    "自检能把对话距离压到历次最低": (
        f"**自检能把对话距离压到历次最低，但会顶出别的轴**（§4.20）：i/对话 距离 "
        f"{K9['i/dialogue']['mean_distance']:.4f}（g9 {K9['g/dialogue']['mean_distance']:.4f}、a' "
        f"{s6['cells']['a/dialogue']['mean_distance']:.4f}），句长 {di['mean_sent_len']:.2f}（g9 "
        f"{dg9['mean_sent_len']:.2f}，p1 {C9[2]['p_onesided']:.4f}）；代价是带外轴 {ob9('i/dialogue')}、"
        f"字数 {K9['i/dialogue']['chars_mean']:.1f}、超 1200 的 {K9['i/dialogue']['n_over_1200']}/6。\n"),
}


def main():
    p = ROOT / "docs" / "report.md"
    t = p.read_text(encoding="utf-8")
    a, b = t.find("## 7 结论"), t.find("## 8 复现")
    blk = t[a:b]
    parts = re.split(r"(?m)^(\d+)\. ", blk)
    head = parts[0]
    items = [parts[k + 1].rstrip("\n") for k in range(1, len(parts), 2)]
    for i, it in enumerate(items):
        for key, new in ITEMS.items():
            if it.startswith(key) or it[:24].startswith(key) or key in it[:26]:
                items[i] = new.rstrip("\n")
                break
    t = t[:a] + head + "\n".join(f"{i + 1}. {it}" for i, it in enumerate(items)) + "\n\n" + t[b:]
    p.write_text(t, encoding="utf-8")

    PROG35 = (f"35. **R8（第一轮）：写高目标 + 显式 cv/短句下限 → 两场景首次同时全轴在带内**：\n"
              f"    g/对话 带外 0、距离 {K8['g/dialogue']['mean_distance']:.4f}（对照 {K8['a/dialogue']['mean_distance']:.4f}）；\n"
              f"    g/战斗 带外 0、距离 {K8['g/combat']['mean_distance']:.4f}（对照 {K8['a/combat']['mean_distance']:.4f}）；\n"
              f"    预注册 4 条过 {s8['n_pass_bonferroni']} 条（α=0.0125）。消融 h 塌回 {hc['mean_sent_len']:.2f}、\n"
              f"    {len(K8['h/combat']['outside_band'])} 轴出带 → 均句长目标不可省。\n"
              f"    校准：说 32 落 {dg8['mean_sent_len']:.2f}、说 30 落 {cg8['mean_sent_len']:.2f}（作者对白 "
              f"{DD['mean_sent_len']:.2f} / 动作 {AD['mean_sent_len']:.2f}）→ 目标写高 5–7 字。\n")
    PROG36 = (f"36. **R9（第二轮）：g 只部分复现；自检把对话距离压到历次最低**：\n"
              f"    漂移 {drift_d:.2f}/{drift_c:.2f} 字（远小于 R6 的 5.9），但带外轴 {ob9('g/dialogue')} / {ob9('g/combat')}；\n"
              f"    i/对话 距离 {K9['i/dialogue']['mean_distance']:.4f}、句长 {di['mean_sent_len']:.2f}"
              f"（p1 {C9[2]['p_onesided']:.4f}）、带外 {ob9('i/dialogue')}、字数 {K9['i/dialogue']['chars_mean']:.1f}、\n"
              f"    超 1200 的 {K9['i/dialogue']['n_over_1200']}/6。H-R9a 过（≤12 p1 {C9[0]['p_onesided']:.4f}）；\n"
              f"    H-R9b 是本轮预注册口径写错（战斗目标是保住短句，不该按下降注册）。\n"
              f"    判据决定：§4.21 起「带外轴数为主、复合距离为辅」。下一轮 R10：自检含字数、目标略降。\n")
    pr = ROOT / "PROGRESS.md"
    s = pr.read_text(encoding="utf-8")
    parts = re.split(r"(?m)^(3[56])\. ", s)
    out, i = [], 1
    while i < len(parts):
        num, body = parts[i], parts[i + 1]
        if num == "35":
            out.append(PROG35)
        elif num == "36":
            out.append(PROG36)
        else:
            out.append(f"{num}. {body}")
        i += 2
    s = parts[0] + "".join(out)
    pr.write_text(s, encoding="utf-8")
    print("§7 17–20 与 PROGRESS 35/36 已按 JSON 重渲染")


if __name__ == "__main__":
    main()
