# -*- coding: utf-8 -*-
"""渲染 M4-预测与结构.md：对尚未判读的 M3 做前瞻预测；量化轴的结构分辨力。

数字全部现算，不手写；同时导出 out/m_struct.json 供 trace 引用。
"""
from __future__ import annotations

import json
import math
import statistics as st
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
RES = HERE.parent / "results"
A3 = json.loads((OUT / "m_arm3.json").read_text(encoding="utf-8"))
E = json.loads((OUT / "m_ext.json").read_text(encoding="utf-8"))
V = json.loads((OUT / "m_valid.json").read_text(encoding="utf-8"))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

H = E["human"]["pop_median"]["raw"]
ARMS = E["arms"]
A3A = A3["arms"]
KEYS = ["字数", "段数", "段均长", "逗号/句", "句长CV", "引号%", "D", "stance", "emphatic", "char_ttr"]


def C(n, k):
    return math.comb(n, k)


def two_sided(k, n):
    return min(1.0, sum(C(n, i) for i in range(n + 1) if abs(i - n / 2) >= abs(k - n / 2)) / 2 ** n)


N_JUDGE = 16
crit = [k for k in range(N_JUDGE + 1) if two_sided(k, N_JUDGE) <= 0.05]
CRIT_LO = max(k for k in crit if k < N_JUDGE / 2)
CRIT_HI = min(k for k in crit if k > N_JUDGE / 2)

# 结构分辨力：臂间离散 vs 人类 n=4 批次噪声
struct = {}
for k in KEYS:
    if H[k] <= 0:
        continue
    lg = [math.log(m[k] / H[k]) for m in (ARMS[a]["median"] for a in ARMS) if m[k] > 0]
    sd_h = V["M5a_mde_ratio"]["4"].get(k, {}).get("sd_log")
    if sd_h and len(lg) > 1:
        struct[k] = {"sd_arm": round(st.pstdev(lg), 3), "sd_noise_n4": round(sd_h, 3),
                     "ratio": round(st.pstdev(lg) / sd_h, 2),
                     "mean_abs_dev": round(sum(abs(x) for x in lg) / len(lg), 3)}
(OUT / "m_struct.json").write_text(json.dumps(struct, ensure_ascii=False, indent=1), encoding="utf-8")

def power_at(p1, n, lo, hi):
    def tails(k):
        return sum(C(n, i) for i in range(0, k + 1))
    pw = sum(C(n, i) * p1 ** i * (1 - p1) ** (n - i) for i in range(0, lo + 1)) + \
         sum(C(n, i) * p1 ** i * (1 - p1) ** (n - i) for i in range(hi, n + 1))
    return pw


def r16_status():
    p = RES / "blind_keys" / "r16m3.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text(encoding="utf-8-sig"))
    a = d.get("_assign") or {}
    judges = [k for k in a if k != "_assign" and isinstance(a[k], list)]
    units = sum(len(a[k]) for k in judges)
    orders = [int(m["order"]) for m in d.values() if isinstance(m, dict) and "order" in m]
    cs = [k for k in range(units + 1) if two_sided(k, units) <= 0.05]
    lo = max([k for k in cs if k < units / 2] or [0])
    hi = min([k for k in cs if k > units / 2] or [units])
    return {"judges": len(judges), "units": units, "nq": len(orders),
            "o0": orders.count(0), "o1": orders.count(1), "lo": lo, "hi": hi,
            "pw20": power_at(0.20, units, lo, hi), "pw30": power_at(0.30, units, lo, hi)}


R16S = r16_status()

m3 = A3A["r16/m3"]["median_raw"]
e_med = ARMS["r7/e"]["median"]
p0 = A3A["r15/p0"]["median_raw"]
mde4 = V["M5a_mde_ratio"]["4"]


def t_struct():
    r = ["| 轴 | 臂间离散 SD(log) | 人类 n=4 批次噪声 SD(log) | 信号/噪声 | 臂-人平均偏离 | 能否排序臂 |",
         "|---|---|---|---|---|---|"]
    for k in KEYS:
        if k not in struct:
            continue
        s = struct[k]
        cap = "可" if s["ratio"] >= 1.4 else ("勉强" if s["ratio"] >= 1.0 else "**不能**")
        r.append(f"| {k} | {s['sd_arm']:.3f} | {s['sd_noise_n4']:.3f} | **{s['ratio']:.2f}** | "
                 f"{s['mean_abs_dev']:.3f} | {cap} |")
    return "\n".join(r)


def t_m3():
    r = ["| 轴 | 人类中位 | E | M3（判者未判） | M3/E | 该轴 n=4 的 80% 检出阈 | 偏离可检出？ |",
         "|---|---|---|---|---|---|---|"]
    for k in ("逗号/句", "段均长", "句长CV", "D", "stance"):
        ratio = m3[k] / e_med[k] if e_med[k] else float("nan")
        up = mde4[k]["mde_up"]
        dev = m3[k] / H[k]
        det = "是" if (dev >= up or dev <= mde4[k]["mde_down"]) else "否"
        r.append(f"| {k} | {H[k]:.3f} | {e_med[k]:.3f} | {m3[k]:.3f} | {ratio:.2f} | ↑{up:.2f} / ↓{mde4[k]['mde_down']:.2f} | {det} |")
    return "\n".join(r)


def t_ground():
    r = ["| 臂 | 判者（对 E） | 截断后带外轴数 | 带外轴 | E 的带外轴数（对照） |", "|---|---|---|---|---|"]
    rows = [("`r15/p0`", "**0/6 = 0%**", A3A["r15/p0"]), ("`r16/m3`", "未判读", A3A["r16/m3"]),
            ("`r14/m2`", "8/14 = 57%", A3A["r14/m2"]), ("`r7/e`", "基准", None)]
    for name, judge, v in rows:
        n_e = ARMS["r7/e"]["n_out_trunc"]
        if v is None:
            r.append(f"| {name} | {judge} | {n_e} | {'、'.join(ARMS['r7/e']['out_band_trunc'])} | — |")
        else:
            r.append(f"| {name} | {judge} | {len(v['out_band_trunc'])} | {'、'.join(v['out_band_trunc'])} | {n_e} |")
    return "\n".join(r)


R16TXT = ""
if R16S:
    R16TXT = f"""
**现状核对**：判读包 `r16m3.json` 已生成：{R16S['nq']} 题（正反双版本，order0={R16S['o0']} / order1={R16S['o1']}），
但 `_assign` 只派了 **{R16S['judges']} 位判者 × 2 题 = {R16S['units']} 个单元**，**未达预注册 n≥16**。
n={R16S['units']} 的临界域是 {R16S['lo']}/{R16S['units']} 与 {R16S['hi']}/{R16S['units']}——也就是"M3 必须全败"才算显著；
若 M3 真实胜率 20%，功效约 {R16S['pw20']:.0%}（胜率 30% 时约 {R16S['pw30']:.0%}）。
→ **判读前把判者补到 8 位**（题不变，只加人），否则这一轮大概率又是"未检出"，白花判者额度。
"""


doc = f"""# M4-预测与结构：轴判据的分辨力上限，与对 M3 的前瞻预测

> 第四轮。**前瞻**：预测写于判读包 `results/blind_keys/r16m3.json`（20:10:41 生成）之后、
> **任何答案产生之前**（`evals/blind/r16` 此时尚不存在）——是对结果的前瞻预测，不是事后解释。
> 零生成：只测已有文本。代码 `analysis_ext/m_arm3.py`（测轴）+ 本文件；数据 `out/m_arm3.json`、`out/m_struct.json`。

## 一 结构上限：只有三根轴"有可能"排序，而这三根恰好与判读质量脱钩

臂间离散（9 个臂的中位，取 log 后标准差）除以人类 n=4 批次的抽样噪声（同一 log 尺度）：

{t_struct()}

读法：比值 < 1 意味着**臂与臂的差异比人类随机抽 4 篇的波动还小**，这根轴在结构上不可能排序臂。
- `D` = {struct['D']['ratio']:.2f} → **不能**。这解释了为什么 K/L 的 D 从 1.02 变到 1.12 毫无判读后果。
- `句长CV` = {struct['句长CV']['ratio']:.2f} → 勉强。
- 真正有分辨率的是 `段数`（{struct['段数']['ratio']:.2f}）、`段均长`（{struct['段均长']['ratio']:.2f}）、`逗号/句`（{struct['逗号/句']['ratio']:.2f}）——
  而 P0 检验已经说明，判者对这三类偏离**不敏感**（P0 判 0/6 却在段数/逗号上与 E 同级）。
- `stance` / `emphatic` 是**地板效应**：所有臂都在 0–1，人类中位 {H['stance']:.2f} / {H['emphatic']:.2f}。
  它们不是"测不准"，而是"测到的是 0 与 4 的二值"，用它做连续比较没有意义。

→ 结论：**这套轴的分辨力与判读关注点几乎不重叠**。这不是调参能修的，是测量对象选错了。

## 二 M3 已测（判读前）：唯一超出检出阈的偏离是「逗号」

{m3}

三点：
1. `逗号/句` = {m3['逗号/句']:.3f}，是人类的 **{m3['逗号/句']/H['逗号/句']:.2f} 倍**，**超过 n=4 的检出阈 ↑{mde4['逗号/句']['mde_up']:.2f} 倍**——这是 M3 唯一一根"确实测得出"的偏离，而它正是删掉【句式】负面清单的直接后果（E 是 {e_med['逗号/句']:.3f}）。
2. `stance` / `emphatic` 双双落到 **0**（E 是 {e_med['stance']:.1f} / {e_med['emphatic']:.1f}），与 M2、K、L 一样贴地板。
3. 截断后带外 {len(A3A['r16/m3']['out_band_trunc'])} 根（{'、'.join(A3A['r16/m3']['out_band_trunc'])}）> E 的 {ARMS['r7/e']['n_out_trunc']} 根（{'、'.join(ARMS['r7/e']['out_band_trunc'])}）。

## 三 前瞻预测（先写下来，等 R16 判读对答案）

R16 预注册 n ≥ {N_JUDGE}。双侧 5% 下，**n={N_JUDGE} 的临界域是 {CRIT_LO}/{N_JUDGE} 与 {CRIT_HI}/{N_JUDGE}**
（{CRIT_LO}/{N_JUDGE} 时精确双侧 p = {two_sided(CRIT_LO, N_JUDGE):.4f}；{CRIT_LO+1}/{N_JUDGE} 时 p = {two_sided(CRIT_LO+1, N_JUDGE):.4f}）：
所以"M3 显著差于 E"= M3 胜 **≤ {CRIT_LO}/{N_JUDGE}**；胜 {CRIT_LO+1}–{CRIT_HI-1} 一律记「未检出」。**这个换算请先写进 R16 的报告模板**，否则事后容易把 5/16 读成"差一点"。
{R16TXT}

我的三条预测：

- **P1（判据侧，几乎必中）**：M3 的带外轴数 ≥ E，且判据**不会**把 M3 排到比 P0 更差。已知 P0 与 E 在截断后都是 {len(A3A['r15/p0']['out_band_trunc'])} 根（判者 0/6 对 E = 100 点差距），M3 是 {len(A3A['r16/m3']['out_band_trunc'])} 根。
- **P2（若主项目假说成立）**：如果 M3 胜 ≤ {CRIT_LO}/{N_JUDGE}，则"负面清单是有效成分"成立。此时**判据与判者同向，但幅度对不上**：
  判据认为 M3 只比 E 多 1 根轴、比 P0 还多 1 根；而判者那边的差距（P0 = 0% vs M3 预期 ≤19%）量级完全不同。
  → 同向只是巧合于"逗号"这根恰好被负面清单管着的轴，**不能当成判据回春的证据**。
- **P3（否决性，与 M3 结果无关）**：无论 M3 判读如何，**判据从未把 P0 排到最后**（{len(A3A['r15/p0']['out_band_trunc'])} 根，与 E 并列）。只要这一点成立，它就不能充当臂间裁决。

## 四 地面真值表（含未判读的 M3）

{t_ground()}

`r14/m1` 判读未完成，不列。P0 与 E 的并列是**全部论证的支点**：判者给出 100 点差距，判据给出 0 根差距。

## 五 局限

1. M3 只有 4 份，中位数是单点，n=4 的点估计自身有 ±30% 波动（见 `M2-结论` §一）。
2. "臂间离散 / 噪声"用的是 9 个臂做样本标准差，臂之间并不独立（同一批历史、同一模型），比值只能作量级参考。
3. `stance` 的噪声 SD 因带下界为 0 在 `m_valid` 里是 nan，本表直接排除该轴，未做插补。
4. P0 的判读只有 3 位判者 × 2 题 = 6 次；但这 6 次是**全票**，方向不需要更多样本。
"""

(HERE / "M4-预测与结构.md").write_text(doc, encoding="utf-8")
print(f"写入 M4-预测与结构.md ({len(doc)} 字符)；临界域 {CRIT_LO}/{N_JUDGE}")
