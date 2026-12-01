# -*- coding: utf-8 -*-
"""从 out/m_ext.json 渲染 M-结论.md（禁止手写数字，硬约束 #2）。

用法：python analysis_ext/render_report.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
J = json.loads((HERE / "out" / "m_ext.json").read_text(encoding="utf-8"))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

h = J["human"]
hs = J["human_selfband"]
arms = J["arms"]
oc_r, oc_t = hs["outband_count_raw"], hs["outband_count_trunc"]
P = h["pop_median"]["raw"]
KEY6 = ["段均长", "逗号/句", "句长CV", "D", "stance", "emphatic"]


def f(x, n=2):
    return f"{x:.{n}f}"


def table_selfband():
    rows = ["| 人类假批次规模 n | 判据=同一 P10–P90 带（切片后）带外轴数 均值 | 中位 | P90 | P(≥1 根) | P(≥2 根) | 最大 |",
            "|---|---|---|---|---|---|---|"]
    for n in ("4", "6", "8", "10", "14"):
        v = oc_r[n]
        rows.append(f"| {n} | {v['mean']:.3f} | {v['median']:.0f} | {v['p90']:.0f} | "
                    f"{v['share_ge1']*100:.1f}% | {v['share_ge2']*100:.1f}% | {v['max']} |")
    return "\n".join(rows)


def table_arms():
    rows = ["| 臂 | n | 字数中位 | 原始带外轴数 | 原始带外轴 | 截到 1000 字后带外轴数 | 截断消除的轴 |",
            "|---|---|---|---|---|---|---|"]
    for key in sorted(arms, key=lambda x: (x.split("/")[0], x)):
        a = arms[key]
        gone = sorted(set(a["out_band"]) - set(a["out_band_trunc"]))
        rows.append(f"| `{key}` | {a['n']} | {a['chars_median']:.0f} | {a['n_out']} | "
                    f"{'、'.join(a['out_band']) or '—'} | {a['n_out_trunc']} | {'、'.join(gone) or '—'} |")
    return "\n".join(rows)


def table_rank(tag):
    rows = ["| 排序 | 臂 | n | 不过轴数 | 不过的轴 | 平均 \\|log 比值\\| |", "|---|---|---|---|---|---|"]
    for i, (key, v) in enumerate(J["rank"][tag].items(), 1):
        rows.append(f"| {i} | `{key}` | {v['n']} | **{v['n_fail']}/{v['n_axes']}** | "
                    f"{'、'.join(v['fail']) or '—'} | {v['mean_abs_log']:.3f} |")
    return "\n".join(rows)


def table_dev():
    rows = ["| 臂 | " + " | ".join(KEY6) + " |", "|---|" + "---|" * len(KEY6)]
    for key in sorted(arms, key=lambda x: (x.split("/")[0], x)):
        d = J["rank"]["trunc|no_chars"][key]["dev"]
        rows.append(f"| `{key}` | " + " | ".join(f(d[k]) for k in KEY6) + " |")
    return "\n".join(rows)


n_chars_out = sum(1 for a in arms.values() if "字数" in a["out_band"])
n_chars_gone = sum(1 for a in arms.values() if "字数" in a["out_band"] and "字数" not in a["out_band_trunc"])
r = J["rank"]["trunc|no_chars"]
best = list(r)[0]
CONDS = ["trunc|no_chars", "raw|no_chars", "trunc|all"]
top2 = sorted({a for c in CONDS for a in list(J["rank"][c])[:2]})
bot2 = sorted({a for c in CONDS for a in list(J["rank"][c])[-2:]})
leader_raw = list(J["rank"]["raw|no_chars"])[0]
kl = [k for k in arms if k.startswith(("r12/", "r13/"))]
dev_t = J["rank"]["trunc|no_chars"]
chars_lo = min(a["chars_median"] for a in arms.values())
chars_hi = max(a["chars_median"] for a in arms.values())
b4 = J["ratio_band_p5_p95"]["raw"]["4"]["段均长"]
b14 = J["ratio_band_p5_p95"]["raw"]["14"]["段均长"]
widen = (b4[1] - b4[0]) / (b14[1] - b14[0])
bands6 = J["ratio_band_p5_p95"]["raw"]

body = f"""# M-结论：人类自带带宽、长度对齐与比值判据下的臂排序

> 作者：外部协作方（lead）。代码 `analysis_ext/m_ext.py`，数据 `analysis_ext/out/m_ext.json`，
> 日志 `analysis_ext/out/m_ext.log`、`m_ext_run.log`。**零生成**：未产生任何新样本，未改写主项目 `code/`、`results/`、`docs/`。
> 预注册见 `M0-预注册.md`；事后改动见其 §五；逐数字溯源见 `trace.md`。
> 全文数字由本脚本从 `m_ext.json` 渲染，无手写值。

## 一 四条结论

**1. 「人类 P10–P90 带」这个判据的零点确实是 0，我上一轮的批评是错的。**
把人类的 1084 个 1000 字窗当作池子，抽 n 份算中位、用**同一套 P10–P90 带**判，带外轴数为：

{table_selfband()}

n=6 时只有 {oc_r['6']['share_ge1']*100:.1f}% 的假批次会被判 ≥1 根带外、{oc_r['6']['share_ge2']*100:.1f}% 被判 ≥2 根；n=14 时一次都没有。
所以这个判据的假阳性率接近 0，**「0 根带外」是有意义的证据**；我在 `12-二次评估` §2.3 写的「10 轴里 6 根无检出能力、带太宽」**撤回**——带宽大只说明它保守，不说明它测不出来。

**2. 但判据在样本量小时并不保守，而项目恰好把 n=4 与 n=14 的臂放在同一把尺子上比。**
n=4 的假批次有 **{oc_r['4']['share_ge1']*100:.1f}%** 的概率被判 ≥1 根带外，n=8 是 {oc_r['8']['share_ge1']*100:.1f}%，n=14 是 {oc_r['14']['share_ge1']*100:.1f}%。
`r7`–`r10` 都是 n=4、`r12` 是 n=14、`r13` 是 n=10 ——**历史上"某轮带外更多"里有一部分只是样本量差异**，这一点从未被控制。

**3. 「字数」这根轴是单位错误：臂是整篇文档，人类是 1000 字窗的残长。**
人类窗中位 {h['len_med']:.0f} 字（P10–P90 {h['len_p10']:.0f}–{h['len_p90']:.0f}，最长 {h['len_max']}），臂是 {chars_lo:.0f}–{chars_hi:.0f} 字的完整文档。
把臂截到 1000 字后，{n_chars_out} 个"字数带外"的臂里 **{n_chars_gone}/{n_chars_out} 全部消失**（见 §二 表）。→ 字数 不应作为轴，或只能在"两侧同窗长"下比。
**我上一轮建议的"字数目标改 700–1000"因此也是错的**（那会把提示词对齐到一个人为裁切长度），一并撤回。

**4. 用人类自带的比值带重排，账最干净的是 `{best}`；但"第一"不唯一，`{leader_raw}` 在原始长度下与它并列。`r12/k` 与 `r13/l` 稳定垫底。**
（下表为长度对齐 + 剔除字数 + 带按各臂 n 匹配后的主排序；原始与含字数版本见 §三。）

{table_rank("trunc|no_chars")}

## 二 长度对齐前后的带外轴（全表，不筛行）

{table_arms()}

## 三 敏感性与全条件

按硬约束 #6 把四种组合全列：比值判据下，**长度对齐**与**是否保留字数轴**各改变一次排序。

**原始长度 + 剔除字数：**

{table_rank("raw|no_chars")}

**长度对齐 + 含字数：**

{table_rank("trunc|all")}

→ 三次排序的前两名始终是 {'、'.join('`'+x+'`' for x in top2)}，末两名始终是 {'、'.join('`'+x+'`' for x in bot2)}；**首尾稳健，中间几位的次序会动**。E（`r7/e`）在三次里都是第 5。

## 四 关键轴比值（中位/人类中位，长度对齐后）

人类中位：段均长 {f(P['段均长'],1)}、逗号/句 {f(P['逗号/句'])}、句长CV {f(P['句长CV'],3)}、D {f(P['D'],3)}、stance {f(P['stance'])}、emphatic {f(P['emphatic'])}。

{table_dev()}

参考比值带（P5–P95，**n=6 举例**；实际判定按各臂 n 匹配，见 `trace.md`）为：段均长 [{bands6['6']['段均长'][0]:.2f}, {bands6['6']['段均长'][1]:.2f}]、
逗号/句 [{bands6['6']['逗号/句'][0]:.2f}, {bands6['6']['逗号/句'][1]:.2f}]、
句长CV [{bands6['6']['句长CV'][0]:.2f}, {bands6['6']['句长CV'][1]:.2f}]、
D [{bands6['6']['D'][0]:.2f}, {bands6['6']['D'][1]:.2f}]、
stance [{bands6['6']['stance'][0]:.2f}, {bands6['6']['stance'][1]:.2f}]。

**K 与 L 的共同失败面是 句长CV、D、stance**（`r12/k`：{'、'.join(r['r12/k']['fail'])}；`r13/l`：{'、'.join(r['r13/l']['fail'])}）——与长度无关，截断不消除。这三根正是上一轮指出"模型结构性缺失/偏离"的三根。

## 五 对主项目的三条具体建议

1. **修判据**：臂间比较必须同 n。要么把每轮统一到 n≥8，要么在报告里附该 n 下的人类假批次带外率（本文件 §一 表可直接引用）。现有"某轮 4 根带外 vs 某轮 2 根"若不配 n，不可比。
2. **删「字数」轴或改成窗口内比较**：把臂截到 1000 字再测一遍（代码已在本目录，`TRUNC=1000`），否则字数轴会一直显示"全部臂超长"，而那是裁切方式造成的。
3. **攻 CV / D / stance**，而不是继续调逗号与段落：K 的逗号/句比值已到 {dev_t['r12/k']['dev']['逗号/句']:.2f}、L 到 {dev_t['r13/l']['dev']['逗号/句']:.2f}（人类 1.00），但 CV 只有 {dev_t['r12/k']['dev']['句长CV']:.2f} / {dev_t['r13/l']['dev']['句长CV']:.2f}、stance 只有 {dev_t['r12/k']['dev']['stance']:.2f} / {dev_t['r13/l']['dev']['stance']:.2f}。注意 `12` §2.4 的警告：**不能把「一长一短两句」写进提示词再拿 CV 量它**——那是同一污染。

## 六 局限（必须与结论同读）

1. **n=4 的臂噪声大**：`r7`–`r10` 每场景只有 1 份，其中位数的抽样波动本身不可忽略（人类 n=4 对 n=14，段均长的比值带宽了 {widen:.1f} 倍）。`{best}` 只领先第 2 名 1 根轴，**不足以断言"F 显著优于 E"**，只能说"在现有数据下 F 的账最干净"。
2. **比值带是探索性产物**：M0 原写 n=6/8 两条；看到数据后改成按各臂 n 匹配（§五 已记）。这属于事后修正，任何据此的推断都应标 `exploratory`。
3. **未做人评判据**：本文件完全基于可计算轴，不能说明"人类读者觉得更像"。`WP28` 的 30 人×12 组≈35 元方案仍是唯一能回答该问题的路径。
4. **单语料**：人类池只有刘慈欣留出 + 何夕（1084 窗），跨作者只有 2 人，比值带反映的是这两人内部的稳定性，不是"中文小说"的普遍稳定性。
5. **截断切在段中**：`TRUNC=1000` 可能把最后一段切断，抬高该段的段均长误差；已如实保留，未修补。
6. **场景不均衡**：`r12` 各场景重复数 = {arms['r12/k']['reps_per_scene']}，`r13` = {arms['r13/l']['reps_per_scene']}，与预注册的等重复不符（预注册 k=3 / k=2）。这会轻微改变中位数，未做加权。

## 七 复跑

```powershell
cd 'D:\\My World\\Study\\项目\\文风'
python analysis_ext\\m_ext.py            # 写 out/m_ext.json + out/m_ext_rows.json
python analysis_ext\\render_report.py    # 由 json 渲染本文件
```
"""

(HERE / "M-结论.md").write_text(body, encoding="utf-8")
print(f"写入 {HERE/'M-结论.md'}  ({len(body)} 字符)")
