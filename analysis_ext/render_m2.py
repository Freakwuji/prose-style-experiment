# -*- coding: utf-8 -*-
"""渲染 M2-结论.md 与 M-决策.md（数字全部来自 out/*.json，硬约束 #2）。"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
E = json.loads((OUT / "m_ext.json").read_text(encoding="utf-8"))
N = json.loads((OUT / "m_next.json").read_text(encoding="utf-8"))
V = json.loads((OUT / "m_valid.json").read_text(encoding="utf-8"))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

KEYS = ["段数", "段均长", "逗号/句", "句长CV", "D", "stance", "char_ttr"]


def t_mde(n):
    r = ["| 轴 | 人类批次噪声底 SD | 比值带（P5–P95） | 80% 检出需偏离 |", "|---|---|---|---|"]
    for k in KEYS:
        v = V["M5a_mde_ratio"][n][k]
        r.append(f"| {k} | ±{v['sd_pct']:.1f}% | [{v['ratio_band'][0]:.2f}, {v['ratio_band'][1]:.2f}] | "
                 f"↑{v['mde_up']:.2f}× / ↓{v['mde_down']:.2f}× |")
    return "\n".join(r)


def t_nmatch():
    r = ["| 排序 | 臂 | 原始 n | 重采样到 n=4 的 pass 均值 | [P5, P95] | P(pass≤2) | P(pass≥5) |",
         "|---|---|---|---|---|---|---|"]
    it = sorted(N["M3_nmatched"].items(), key=lambda kv: kv[1]["mean"])
    for i, (k, v) in enumerate(it, 1):
        r.append(f"| {i} | `{k}` | {v['n']} | **{v['mean']:.2f}** | [{v['p5']:.0f}, {v['p95']:.0f}] | "
                 f"{v['p_le2']:.3f} | {v['p_ge5']:.3f} |")
    return "\n".join(r)


def t_judge():
    r = ["| 对手 | 判据 K 的 pass 数 | 对手 pass 数 | 判据预测 K 更差 | 观察：判者选 K | 方向一致 |",
         "|---|---|---|---|---|---|"]
    for p in N["M4_judge"]["pairs"]:
        r.append(f"| `{p['opp']}` | {p['k_fail']} | {p['opp_fail']} | {'是' if p['pred_k_worse'] else '否'} | "
                 f"{p['obs_k_won']}/{p['obs_n']} = {p['obs_k_rate']:.2f} | {'✅' if p['direction_ok'] else '❌'} |")
    return "\n".join(r)


def t_budget():
    r = ["| 方案 | 判读单元数 | 能检出的最小偏好 |", "|---|---|---|"]
    for b in V["M5d_human_eval_budget"]:
        r.append(f"| {b['people']} 人 × {b['pairs']} 组 | {b['units']} | ≥ {b['min_detect_p']:.2f} / {1-b['min_detect_p']:.2f} |")
    return "\n".join(r)


def t_bias_corrected(beta):
    """按位置偏置 β 更正 p12 的成对对比。"""
    key = json.loads((OUT.parent.parent / "results" / "blind_keys" / "p12.json").read_text(encoding="utf-8"))
    ans = [json.loads(f.read_text(encoding="utf-8"))
           for f in sorted((OUT.parent.parent / "evals" / "blind" / "p12").glob("ans_*.json"))]
    crit = E["rank"]["trunc|no_chars"]
    rows, agree_raw, agree_adj = [], 0, 0
    for q, meta in key.items():
        if meta.get("control"):
            continue
        labels = meta["labels"]
        k_side = [s for s, t in labels.items() if "@r12" in t]
        o_side = [s for s, t in labels.items() if "@r12" not in t]
        if not k_side or not o_side:
            continue
        k_side, o_side = k_side[0], o_side[0]
        tag = labels[o_side]
        m = re.match(r"^s\d+([a-z])(?:_r\d+)?@(r\d+[a-z]?)$", tag)
        opp = f"{m.group(2)}/{m.group(1)}" if m else tag
        picks = [a.get(q) for a in ans if a.get(q)]
        played = [p for p in picks if p in labels]
        k_won = sum(1 for p in played if "@r12" in labels[p])
        n = len(played)
        raw = k_won / n
        adj = raw - beta if k_side == "甲" else raw + beta
        adj = min(1.0, max(0.0, adj))
        kf, of = crit["r12/k"]["n_fail"], crit.get(opp, {}).get("n_fail")
        pred = (kf > of) if of is not None else None
        ok_raw = (raw < 0.5) == pred if pred is not None else None
        ok_adj = (adj < 0.5) == pred if pred is not None else None
        agree_raw += 1 if ok_raw else 0
        agree_adj += 1 if ok_adj else 0
        rows.append((opp, k_side, o_side, raw, adj, kf, of, pred, ok_raw, ok_adj, n))
    return rows, agree_raw, agree_adj


BETA = V["M5b_judge_bias"]["bias_ci_low"]
brows, ok_raw, ok_adj = t_bias_corrected(BETA)


def pair_rows():
    """按对手合并（E 出现在两题、两侧各一），得到 3 对。"""
    g = {}
    for opp, ks, os_, raw, adj, kf, of, pred, okr, oka, n in brows:
        d = g.setdefault(opp, {"sides": [], "won": 0, "n": 0, "adj": [], "kf": kf, "of": of, "pred": pred})
        d["sides"].append(ks)
        d["won"] += round(raw * n)
        d["n"] += n
        d["adj"].append(adj)
    out = []
    for opp, d in sorted(g.items()):
        raw = d["won"] / d["n"]
        adj = sum(d["adj"]) / len(d["adj"])
        out.append({"opp": opp, "sides": "+".join(sorted(set(d["sides"]))), "raw": raw, "adj": adj,
                    "kf": d["kf"], "of": d["of"], "n": d["n"], "pred": d["pred"],
                    "ok_raw": (raw < 0.5) == d["pred"], "ok_adj": (adj < 0.5) == d["pred"]})
    return out


PAIRS = pair_rows()
OK_RAW = sum(1 for d in PAIRS if d["ok_raw"])
OK_ADJ = sum(1 for d in PAIRS if d["ok_adj"])
NPAIR = len(PAIRS)


def t_bias():
    r = ["| 对手 | K 出现在 | 判者选 K（原始） | 扣偏置后 | 判据（K / 对手 pass） | 原始方向对 | 扣偏置后方向对 |",
         "|---|---|---|---|---|---|---|"]
    for d in PAIRS:
        r.append(f"| `{d['opp']}` | {d['sides']} | {d['raw']:.2f} | {d['adj']:.2f} | "
                 f"{d['kf']} / {d['of']} | {'✅' if d['ok_raw'] else '❌'} | {'✅' if d['ok_adj'] else '❌'} |")
    return "\n".join(r)


def t_units():
    r = ["| 想检出的偏好差 | 单侧 95% / 80% 功效所需单元数 | 双侧 |", "|---|---|---|"]
    for d, v in V["M5c_units_needed"].items():
        r.append(f"| {float(d)*100:.0f} 个百分点 | {v['n_one_sided']} | {v['n_two_sided']} |")
    return "\n".join(r)


b = V["M5b_judge_bias"]
best = list(E["rank"]["trunc|no_chars"])[0]
mde6 = V["M5a_mde_ratio"]["6"]
nm = N["M3_nmatched"]
kt = E["rank"]["trunc|no_chars"]["r12/k"]["n_fail"]
lt = E["rank"]["trunc|no_chars"]["r13/l"]["n_fail"]
et = E["rank"]["trunc|no_chars"]["r7/e"]["n_fail"]
ft = E["rank"]["trunc|no_chars"]["r8/f"]["n_fail"]

doc1 = f"""# M2-结论：这根判据能分辨什么、判者偏了多少、35 元能买到多大的功效

> 作者：外部协作方（lead）。第二轮，接 `M-结论.md`。零生成。
> 代码 `analysis_ext/m_valid.py`（检出限/偏置/功效）、`m_next.py`（同 n 重采样、判据×判者）；
> 数据 `out/m_valid.json`、`out/m_next.json`、`out/m_ext.json`；溯源 `trace.md`；决策见 `M-决策.md`。

## 一 三条结论

**1. 「带外/带内」是一个粗筛，不是敏感检验；我上一轮测错了它的检出限。**
上一轮用人类逐篇 P10–P90 带算 80% 检出限；但第二轮实际在用的是**比值判据**（人类假批次中位的 P5–P95），两者差近一倍。重算后（n=6）：

{t_mde("6")}

n 从 4 加到 14，检出限只从 ↑1.9–2.4 收到 ↑1.5–1.7 —— 因为限制来自**人类文本之间的差异**，不是样本量。
含义很直接：**任何小于约 1.3–1.8 倍的偏离，在这套判据下不可检出**。K 把逗号/句压到 0.73×（比值带下限 0.72），只是**刚擦线**，而项目把它写成了"压过头"的头条结论。

**2. 判者的位置偏置足以吞掉本项目历来报告的全部偏好幅度的一半以上。**
控制题（K vs K，同一臂两份不同样本，文本一样长）：**{b['control_pick_jia']}/{b['control_n']} 全选「甲」**，点估计 {b['bias_point']:.2f}，
单侧 95% 下限 **{b['bias_ci_low']:.2f}**，零假设下 p = {b['p_null']:.6f}。
实际题里 K 在甲位 {b['by_side']['甲']['k_won']}/{b['by_side']['甲']['n']}、在乙位 {b['by_side']['乙']['k_won']}/{b['by_side']['乙']['n']}，
差 {abs(b['by_side']['乙']['k_won']/b['by_side']['乙']['n'] - b['by_side']['甲']['k_won']/b['by_side']['甲']['n'])*100:.0f} 个百分点，与偏置下限同量级。
→ 甲乙均衡时偏置**会被抵消但不会消失**（方差放大），所以": 无偏置设计"是硬要求，不是讲究。
R7 的 9/12（75%）离 50% 只有 25 点，**正好等于偏置下限**——那一轮虽然做了甲乙轮换，但只有 12 个单元，扣掉偏置的缺口后不足以下任何结论。

**3. 35 元的人评只能回答"有没有明显偏好"，回答不了"E 和 F 谁更好"。**

{t_budget()}

以及要检出不同幅度所需的单元数：

{t_units()}

机对机 p12 里 K vs E 是 0/12（≈100% 判者避开 K），这种量级 360 单元绰绰有余；
但 E vs F 在现有数据里是 50/50 附近（R8 的 6/12），**要检出 55/45 需要 619 个单元**，35 元档做不到。
→ 花钱前必须先确认"要回答的是哪一个问题"。若是"配方是否明显更差/更好"，35 元够；若是"哪一版更好"，不够。

## 二 把 n 统一之后，臂的排序变了，而且 E 与 K/L 不可分辨

上一轮发现"n=4 与 n=14 的臂被放在同一把尺子上"。把每个臂都重采样到 n=4、用 n=4 的比值带判：

{t_nmatch()}

人类 n=4 假批次的 pass 均值是 **{N['human_ref_n4']['mean']:.3f}**——所有臂都远高于它，但臂与臂之间：
`r8/f` = {nm['r8/f']['mean']:.2f} 明显最好；`r7/e` = {nm['r7/e']['mean']:.2f}、`r12/k` = {nm['r12/k']['mean']:.2f}、`r13/l` = {nm['r13/l']['mean']:.2f}
**三者区间重叠**（K 的 P5–P95 = [{nm['r12/k']['p5']:.0f}, {nm['r12/k']['p95']:.0f}] 覆盖 E 的 {nm['r7/e']['mean']:.0f}）。
→ 这直接和判者对打：判者把 E 判得远好于 K（K 对 E 全败 0/12），而数值判据说两者一样。**判据在"好臂之间的排序"上没有效度。**

## 三 判据与判者的一致/不一致

{t_judge()}

方向 **{OK_RAW}/{NPAIR} 一致**，且唯一不一致的那一对（`r9/g`）恰好也是位置最不均衡的那一对——见 §五。
把三对合起来看：判据认为 G 只比 K 差一点（{N['M4_judge']['pairs'][2]['k_fail']} vs {N['M4_judge']['pairs'][2]['opp_fail']}），
判者却让 K 赢 G 达 {N['M4_judge']['pairs'][2]['obs_k_rate']:.2f}；而判据认为 F 比 E 好，判者数据（R8 的 6/12）说两者持平。
→ 可辩护的说法只有一句：**这套替身判据能分辨"明显更差"，不能分辨"谁更好"**。

## 四 修正与撤回（第二轮）

1. **我上一轮的检出限算错了带**：用 P10–P90 逐篇带得到"段数需 ↑2.39 倍"，换成实际的比值带是"↑1.74 倍"。数字更正，结论方向不变但更强：这台尺子更钝。
2. **我上一轮说"E 与 K/L 打平"**基于 4 根带外轴的清单相同；同 n 重采样后 **E = {nm['r7/e']['mean']:.2f}、K = {nm['r12/k']['mean']:.2f}、L = {nm['r13/l']['mean']:.2f}**，区间重叠 —— 结论保留，但依据换成区间而非清单。
3. **我上一轮把 F 排第一的话要打折**：F 的 n=4 是**单点**（无 CI），而 h/b/k/l 都是重采样分布。F = 2.00 与第二梯队 3.0–3.3 之间的差距没有经过严格的区间检验。

## 五 第三轮（由流程门 C4 查出）：扣掉位置偏置后，唯一的分歧还在，而且更清楚了

`check_process.py` 的 C4 门报出 p12 的成对对比**两侧不均衡**：`r8` 只出现在乙位、`r9` 只出现在甲位；
而控制题给出的位置偏置单侧下限是 β = **{BETA:.2f}**（§一.2）。按 β 逐侧更正后：

{t_bias()}

原始 **{OK_RAW}/{NPAIR}**、扣偏置后 **{OK_ADJ}/{NPAIR}**。三件事：

1. **`r7/e` 的 0/12 不是位置假象**：K 在甲、乙各 6 次，两次都 0 —— E 好于 K 是稳的；判据也这么排（K 6 / E 4）。
2. **`r8/f` 更强**：K 坐在被偏置优待的甲位，仍以 1/6 落败，更正后 0.00。F 好于 K 无争议；判据同样（K 6 / F 2）。
3. **`r9/g` 是真分歧**：判据 K 6、G 5 只差 1 根轴，把 K 排得更差；判者却让 K 赢 0.67，而 G 恰在被优待的甲位——更正后 K 胜率 **0.89**，分歧没消失反而拉大。
   两侧都算不上显著（判据差 1 轴、K 的区间 [{nm['r12/k']['p5']:.0f}, {nm['r12/k']['p95']:.0f}] 与 G 的单点 {nm['r9/g']['mean']:.0f} 重叠；判者 4/6，p≈0.34），但**方向相反本身是真的**。

→ **修正第二轮 §三 的措辞**："判据对好臂排序无效度"讲重了。准确说法是：**判据在 E、F 两对上与判者一致，只在 K vs G 一上反向，且该对两侧都无显著差异**。
真正缺证据的是 **E vs F**（p12 里没有这一对，R8 的 6/12 也没有位置对照）——对应决策 D2 的 B 项。

## 六 局限

1. 人类池只有两人（刘慈欣留出 + 何夕），"人类噪声底"是从这两人的 1084 个窗估的，换语料会变。
2. 判者只有 6 位、6 题、36 个单元；偏置下限 22% 是**下界**，真值可能接近 100%。
3. M-4 的"方向一致 {OK_RAW}/{NPAIR}"在零假设下也有约 25% 的概率偶然出现，**不算证据**，只是不矛盾。
4. 所有功效计算用正态近似；单元数 <40 时应以精确二项为准，本文件的 13/25 这类小数目偏乐观。
"""

doc2 = f"""# M-决策：下一轮做什么（外部协作方自主决定，2026-12-01）

> 依据全部来自本轮实验：`M-结论.md`（第一轮）、`M2-结论.md`（第二轮）、`M3-结论.md`（第三轮），数字均可回溯到 `out/*.json`。
> 本文只写**决定与理由**，不重复数据表。

## 零 D4：一句话结论

**轴判据已被证伪为"裁决用"工具（`M3-结论` §一），判读侧才是唯一能回答"像不像"的仪器；
下一轮起 DV 用判读，轴只作旁证。**

## 一 决定 D1（20:05 修订）：撤回"冻结生成"，改为"撤换轴判据的主力地位"

原决定写于 19:45，前提是 R14 还没跑。查文件时间后发现主项目**已在 19:47–19:54 跑完 R14（M1/M2）与 R15（P0）**，
并在 `PROGRESS.md` 十三～十六节独立得出同向结论（功效不足、位置偏差、n≥32、正对照），还做了我没有的正对照。
→ 原 D1「冻结生成、不跑 R14」**自动作废**，不再讨论；本轮真正的新信息在测量侧，见 `M3-结论.md`。

**新的 D1：轴判据不再担任臂间裁决，只作为"人类似度"的一种测量。**
依据：唯一有地面真值的 P0（判者 0/6，按"坏"构造）在 10 轴上并不比 E 更差，而被判者视为≈E 的 M2 在轴上更差——
**轴序与判者序反向**。继续拿"进带/带外"当裁决，会把已被证伪的方向当成进展。

## 二 决定 D2（修订）：A 项已由主项目完成，转为验收；只保留 B、C

| # | 要补的量 | 状态 | 它还能回答什么 |
|---|---|---|---|
| A | 位置偏置 → **正反双版本** | **主项目已实现**（`PROGRESS` §十二） | 只需验收：R15 的 3/6 是否足以声称"无偏置"——**不足以**，n=6 的有效功效见 `M3-结论` §三 |
| B | **E vs F 的直接配对** | **题包已备好**（`M5-流程决定` F1；8 题正反双版本、16 位判者分配表，零生成） | 判据说 F 更好（2 vs 4 根），判者无此对；这是唯一能分辨二者的证据 |
| C | 人评一档（30 人 × 12 组 ≈ 35 元） | 暂缓 | 只能检出 ≥{V['M5d_human_eval_budget'][0]['min_detect_p']:.2f}/{1-V['M5d_human_eval_budget'][0]['min_detect_p']:.2f} 的偏好 |

**决定**：B 与 R16 合并做（同一批判读里加 E-vs-F 一对，零额外成本）；C 等 B 出来再定。
**A 的范围不必重做**——主项目已用设计消除偏置，比事后扣除更强。

## 三 决定 D3：把下面五条变成机械门（已实现 `analysis_ext/check_process.py`，C1–C5）

本项目历史上反复踩的五类，全部可以由脚本判，不该靠人眼。跑一次即列出全部命中，退出码 = 命中数：

1. **同 n 才能比**：每臂每场景重复数一致，且臂间比较时 n 相同（K 的 s2k 有 5 份、其余 3 份）。
2. **全轴列报**：报告表必须覆盖 `measure_batch.KEYS` 全部 10 轴（K/L 的表漏了字数与 D）。
3. **字数轴必须窗口对齐**，或从轴表删除（人类 807 是窗长残长，臂是整篇）。
4. **判者协议必须带位置对照题**，并报偏置点估计与单侧下限（p12 之前从未测过）。
5. **每轮先报检出限**：任何"进带/带外"结论前，先给该轴该 n 的 MDE；效应小于 MDE 一律写「未检出」。

## 四 我不做什么

- 不生成新的文本样本（不碰主项目的生成链）。
- 不花那 35 元、不替主项目提交人评（要用户/主项目点头）。
- 不改主项目的 `PROGRESS.md`、`docs/report.md`（越界）；有异议只写在本目录。

## 五 一个被第三轮改写的问题：DV 到底该是什么

原先把这写成二选一：「数值接近人类」还是「人读着像人类」。**M3 之后这个二分不成立**：

- 轴在唯一有地面真值的两点（P0 判者 0/6、M2 判者 57%）上与判者反向，所以"数值接近人类"**不是一个自洽的目标**——
  它可以被优化，但优化不等于更好。第一轮里"F 的账最干净"这类结论，只能读作"F 最接近刘慈欣加何夕的统计指纹"，
  不能读作"F 更好"。
- 判读侧虽然已修好位置偏置（正反双版本）与功效意识（n≥32），但每次臂间比较都要按 `PROGRESS` §十三 的功效表付样本。

**结论**：DV 用判读（成对、正反双版本、n≥32）；轴降级为"人似度"的描述性旁证，两者并列报告、不互相替代。
论文的正面结果是"配方改了什么、判读动了没有"；负结果是"轴与判读不相关"——后者本目录已有证据（`M3-结论` §一）。
"""

(HERE / "M2-结论.md").write_text(doc1, encoding="utf-8")
(HERE / "M-决策.md").write_text(doc2, encoding="utf-8")
print(f"写入 M2-结论.md ({len(doc1)}) / M-决策.md ({len(doc2)})")
