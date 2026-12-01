# -*- coding: utf-8 -*-
"""渲染 M3-结论.md：用 P0（判者 0/6）检验轴判据的效度；并给 R15 的"无位置偏置"算功效。"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from statistics import NormalDist

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
A3 = json.loads((OUT / "m_arm3.json").read_text(encoding="utf-8"))
E = json.loads((OUT / "m_ext.json").read_text(encoding="utf-8"))
V = json.loads((OUT / "m_valid.json").read_text(encoding="utf-8"))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ND = NormalDist()
H = E["human"]["pop_median"]["raw"]
arm = A3["arms"]
KS = ["句长CV", "引号%", "stance", "D", "段均长", "逗号/句"]


def C(n, k):
    return math.comb(n, k)


def exact_p(k, n):
    """双侧精确二项（p0=.5）。"""
    p = sum(C(n, i) for i in range(n + 1) if abs(i - n / 2) >= abs(k - n / 2)) / 2 ** n
    return min(1.0, p)


def power_two_sided(p1, n=6, alpha=0.05):
    """n 固定，双侧 5%，真值 p1 时的功效（临界域按最小 size 取）。"""
    ks = [k for k in range(n + 1) if exact_p(k, n) <= alpha]
    if not ks:
        return 0.0, []
    lo, hi = min(ks), max(ks)
    pw = sum(C(n, i) * p1 ** i * (1 - p1) ** (n - i) for i in range(0, lo + 1)) + \
         sum(C(n, i) * p1 ** i * (1 - p1) ** (n - i) for i in range(hi, n + 1))
    return pw, ks


def t_pass():
    r = ["| 臂 | 判者结果（对 E） | n | 截断后带外轴数 | 截断后带外轴 | 比值判据带外轴数 |",
         "|---|---|---|---|---|---|"]
    info = [("`r15/p0`", "**0/6 = 0%**（最差）"), ("`r14/m2`", "8/14 = 57%（≈E）"), ("`r14/m1`", "未完成"),
            ("`r7/e`", "基准")]
    for key, judge in info:
        if key == "`r7/e`":
            v = E["arms"]["r7/e"]
            r.append(f"| {key} | {judge} | {v['n']} | {v['n_out_trunc']} | {'、'.join(v['out_band_trunc']) or '—'} | "
                     f"{E['rank']['trunc|no_chars']['r7/e']['n_fail']} |")
        else:
            v = arm[key.strip('`')]
            r.append(f"| {key} | {judge} | {v['n']} | {len(v['out_band_trunc'])} | "
                     f"{'、'.join(v['out_band_trunc']) or '—'} | {len(v['out_band_ratio'])} |")
    return "\n".join(r)


def t_ratio(keys=KS):
    r = ["| 轴 | 人类中位 | E | P0（判者 0/6） | M2（判者 ≈E） |", "|---|---|---|---|---|"]
    for k in keys:
        r.append(f"| {k} | {H[k]:.3f} | {E['arms']['r7/e']['median'][k]:.3f} | "
                 f"{arm['r15/p0']['median_raw'][k]:.3f} | {arm['r14/m2']['median_raw'][k]:.3f} |")
    return "\n".join(r)


pw22, ks6 = power_two_sided(0.72, 6)
pw22b, _ = power_two_sided(0.75, 6)
b = V["M5b_judge_bias"]
band_txt = E["human"]["band_p10_p90"]["引号%"]

doc = f"""# M3-结论：唯一有地面真值的臂，把轴判据证伪了

> 第三轮。零生成，只测已有样本：`results/samples_r15`（P0）与 `results/samples_r14`（M1/M2）。
> 代码 `analysis_ext/m_arm3.py`，数据 `out/m_arm3.json`；口径同前（截断 1000 字、比值带按 n 匹配）。

## 一 结果：判者说最差的臂，轴判据说它和 E 一样好

P0 是**按"坏"构造**的臂（排比开头、句长均匀、每段金句、四字短语连用），主项目的正对照里它对 E **0/6 全败**——
这是全部历史中唯一有地面真值的臂。把它和 M2（判者 8/14 = 57%，与 E 无差别）一起测：

{t_pass()}

`r14/m1` 的判读未完成（`PROGRESS` §十三：s2m1 连续 3 次生成失败），表中仍按已有 {arm['r14/m1']['n']} 份样本测了轴，只作参考不参与排序。
关键对比是 **P0 与 M2 的次序反了**：判者把 P0 判成最差（0/6）、把 M2 判成与 E 无差别（57%），
而轴判据给 P0 只有 {len(arm['r15/p0']['out_band_trunc'])} 根带外、给 M2 却是 {len(arm['r14/m2']['out_band_trunc'])} 根——
**轴判据认为 M2 比 P0 更偏离人类，恰好与判者相反。**

## 二 为什么：几根轴与"判者喜欢"根本不是一回事

{t_ratio()}

三件事一眼可见：

1. **E 的 stance = {E['arms']['r7/e']['median']['stance']:.2f}（人类 {H['stance']:.2f}）严重带外，却赢下所有历史判读。**
   模糊限定词少在数值上"不像人类"，在判读上却是优点。这根轴的"人类目标"是刘慈欣的个人习惯，不是读者审美。
2. **P0 的引号% = {arm['r15/p0']['median_raw']['引号%']:.2f}（几乎无对白，人类 {H['引号%']:.2f}），却没有被判带外**——
   因为在人类逐篇分布里，引号% 的 P10 就是 **{band_txt[0]:.0f}**。这是"逐篇 P10–P90 带"的结构性盲点：
   **只要人类有一批无对白窗口，带的下界就是 0，"完全没有对白"就永远不会被判出格。**
3. P0 的句长CV = {arm['r15/p0']['median_raw']['句长CV']:.3f}（被构造成均匀），人类 {H['句长CV']:.3f}——这根轴确实抓到了它，但 M2 的 CV 更低（{arm['r14/m2']['median_raw']['句长CV']:.3f}）。
   也就是说：**"句子均匀"这根轴能看见 P0，却看不见 P0 为什么比 M2 差。**

## 三 顺带修正主项目 R15 的一个说法：n=6 证明不了"无位置偏置"

`PROGRESS` §十五 写"位置偏好 3/6 = 50%（无位置偏差）"。按精确二项（双侧 5%）：

- n=6 时唯一不拒绝的临界域是 0/6 与 6/6（size = {exact_p(6,6):.3f}）；
- 若真实偏置为 22 个百分点（p₁ = 0.72，即本项目控制题给出的下限 {b['bias_ci_low']:.2f}），**功效只有 {pw22:.2f}**；
- 即使真实偏置是 25 点（p₁ = 0.75），功效也只有 {pw22b:.2f}。

→ 3/6 与 50% 完全相容，**但它是在 14%–17% 的功效下得到的**，不能作为"偏置已消除"的证据。
真正的证据是**设计**（正反双版本让偏置在配对内抵消），不是这个 3/6。

## 四 结论与撤回

1. **轴判据不能担任臂间裁决**（新结论）。方向不是"太钝"，而是**在唯一有真值的两点上与判者反向**。
   它可以继续作为"人类似度"的一个描述性测量，与判读并列报告，但**不能互相替代**，更不能拿"进带"当论文的主结果。
2. **撤回我第二轮"判据在 E、F 两对上与判者一致，只在 K vs G 反向"的乐观措辞**：那是在 K 与 E/F 这种"巨差"上的方向一致；
   一旦换成 P0（更大的差），轴判据就给不出判者给出的次序。**方向一致可能只发生在轴恰好与质量同向的少数对上。**
3. **对主项目 R16（负面清单假说）的建议**：它用判读检验、n≥16 正反双版本，方向是对的；
   建议同批顺带测 M3 的轴值——若 M3 与 E 的轴几乎相同而判者不同，那又是一条"轴≠判者"的证据，成本几乎为零。

## 五 局限

1. P0 的地面真值来自 **3 位判者 × 2 题 = 6 次判读**（0/6，精确双侧 p = {exact_p(6,6):.3f}）；n 很小，但方向不需要更多样本就能确定。
2. M1 判读未完成、生成还失败过，本文件只把它当参考，不参与排序。
3. P0/M1/M2 各 4 份（或 3 份），轴中位数是**单点**，没有区间；F/P0 这类 n=4 的点估计本身有 ±30% 波动（见 `M2-结论` §一 的 SD 表）。
4. 本文件全部是测量侧，不含任何新的判读；判者数据取自 `PROGRESS` 与 `results/blind_keys/r15p0.json`。
"""

(HERE / "M3-结论.md").write_text(doc, encoding="utf-8")
print(f"写入 M3-结论.md ({len(doc)} 字符)")
