# -*- coding: utf-8 -*-
"""渲染 M6-装饰轴检验.md：用真实人类分布 + 逐题方向检验，回答"修饰密度能否当 DV"。"""
from __future__ import annotations

import json
import math
import statistics as st
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
D = json.loads((OUT / "m_deco.json").read_text(encoding="utf-8"))
D2 = json.loads((OUT / "m_deco2.json").read_text(encoding="utf-8"))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HM, HB, HN = D["human"]["median"], D["human"]["band_p10_p90"], D["human"]["noise_n4_log"]
ARMS, RES, SP = D["arms"], D["resolution"], D["spearman"]
ROWS = D2["rows"]
HYP = ["H1_de_less", "H2_de_near", "H3_sim_less", "H4_sim_near"]
HN_CN = {"H1_de_less": "选「的」更少", "H2_de_near": "选「的」更接近人类中位",
         "H3_sim_less": "选明喻更少", "H4_sim_near": "选明喻更接近人类中位"}


def C(n, k):
    return math.comb(n, k)


def two(k, n):
    return min(1.0, sum(C(n, i) for i in range(n + 1) if abs(i - n / 2) >= abs(k - n / 2)) / 2 ** n)


def crit(n):
    cs = [k for k in range(n + 1) if two(k, n) <= 0.05]
    return max([k for k in cs if k < n / 2] or [0]), min([k for k in cs if k > n / 2] or [n])


def power(p1, n):
    lo, hi = crit(n)
    return (sum(C(n, i) * p1 ** i * (1 - p1) ** (n - i) for i in range(0, lo + 1)) +
            sum(C(n, i) * p1 ** i * (1 - p1) ** (n - i) for i in range(hi, n + 1)))


def t_band():
    r = ["| 轴 | 人类 P10–P90 | 人类中位 | 带内臂数 / 总臂数 | 带外臂 |", "|---|---|---|---|---|"]
    arms = list(ARMS)
    for k, nm in (("sim", "明喻/千字"), ("aa", "叠字修饰/千字"), ("de", "「的」/千字")):
        lo, hi = HB[k]
        inside = [a for a in arms if lo <= ARMS[a][k]["median"] <= hi]
        out_ = [a for a in arms if a not in inside]
        r.append(f"| {nm} | {lo:.2f} – {hi:.2f} | {HM[k]:.2f} | **{len(inside)}/{len(arms)}** | "
                 f"{'、'.join(f'`{a}`' for a in out_) or '—'} |")
    return "\n".join(r)


def t_arms():
    r = ["| 臂 | 判者校正差 | 明喻/千字 | 明喻/人类 | 「的」/千字 | 「的」/人类 | 叠字/千字 |",
         "|---|---|---|---|---|---|---|"]
    for a, rec in ARMS.items():
        jd = rec["judge_delta"]
        r.append(f"| `{a}` | {jd:+.0f} | {rec['sim']['median']:.2f} | ×{rec['sim']['ratio']:.2f} | "
                 f"{rec['de']['median']:.2f} | ×{rec['de']['ratio']:.2f} | {rec['aa']['median']:.2f} |")
    return "\n".join(r)


def t_hyp():
    r = ["| 假设 | 命中 / 判读数 | 命中率 | 精确双侧 p |", "|---|---|---|---|"]
    for h in HYP:
        v = D2["pooled"][h]
        r.append(f"| {HN_CN[h]} | {v['hit']}/{v['n']} | **{v['acc']:.1%}** | {v['p']:.3f} |")
    return "\n".join(r)


def t_packets():
    r = ["| 包 | 变体臂 | 判者选变体 | 命中率 | 精确 p | n 的临界域 |", "|---|---|---|---|---|---|"]
    for tag, v in D2["variant_wins"].items():
        n, k = v["n"], v["hit"]
        lo, hi = crit(n)
        r.append(f"| `{tag}` | {v['variant']} | {k}/{n} | {v['rate']:.1%} | {v['p']:.3f} | "
                 f"≤{lo} 或 ≥{hi} |")
    return "\n".join(r)


# 同对内差异 vs 人类自然变异
def pair_gaps():
    seen, gaps = set(), {"sim": [], "de": []}
    for r in ROWS:
        key = (r["tag"], r["q"], r["judge"])
        if key in seen:
            continue
        seen.add(key)
        for k in gaps:
            a, b = r[f"{k}_甲"], r[f"{k}_乙"]
            if a > 0 and b > 0:
                gaps[k].append(abs(math.log(a / b)))
    return gaps


GAPS = pair_gaps()


def t_gap():
    r = ["| 轴 | 同对内 \\|log 比\\| 中位 | 人类 P10–P90 的 log 跨度 | 同对差异 / 人类跨度 |",
         "|---|---|---|---|"]
    for k, nm in (("sim", "明喻"), ("de", "「的」")):
        lo, hi = HB[k]
        span = math.log(hi / lo) if lo > 0 and hi > 0 else float("nan")
        med = st.median(GAPS[k]) if GAPS[k] else float("nan")
        r.append(f"| {nm} | {med:.3f} | {span:.2f} | **{med/span:.0%}** |" if span == span else
                 f"| {nm} | {med:.3f} | —（带下界为 0，跨度无定义） | — |")
    return "\n".join(r)


N3 = D2["variant_wins"].get("r16m3", {}).get("n", 0)
K3 = D2["variant_wins"].get("r16m3", {}).get("hit", 0)
LO3, HI3 = crit(N3) if N3 else (0, 0)
P0N = D2["variant_wins"].get("r15p0", {})

doc = f"""# M6-装饰轴检验：判者嘴上说的那根轴，落到逐题上预测不了任何一次选择

> 第六轮。零生成。代码 `analysis_ext/m_deco.py`（人类分布 + 臂级）、`m_deco2.py`（逐题方向检验）；
> 数据 `out/m_deco.json`、`out/m_deco2.json`。
> 被测对象是项目 R14–R18 从判者自由文本里提炼出的"修饰密度"族（`code/probe_arms.py` 的四根）。

## 一 先修一个基准问题：项目比的是 4 篇人类参照，这里有 1084 个人类窗口

项目的 `probe_arms.py` 用 s1–s4 四篇人类原文当参照，报"人类 1.75–3.88"。
把同一组特征放到真实人类池上（刘慈欣留出 + 何夕，{D['human']['n_windows']} 个窗）：

{t_band()}

**关键一行是明喻**：人类带的**下界是 {HB['sim'][0]:.2f}**——人类的场景里本来就有一大批完全不用比喻。
所以"禁比喻"的 M5（明喻 {ARMS['r18/m5']['sim']['median']:.2f}）**落在人类带内**，不是一个可被惩罚的偏离。
这与第一轮 `引号%` 的 P10 = 0 是同一个结构性盲点：**任何"下限为 0"的密度轴，都无法惩罚"过少"。**

## 二 臂级：七臂里六个在带内，唯一的带外者是 P0

{t_arms()}

`P0` 的明喻密度是人类的 **×{ARMS['r15/p0']['sim']['ratio']:.2f}**，是唯一一根真正出带的——
而它恰好也是判者唯一给出干脆否决的臂（{P0N.get('hit')}/{P0N.get('n')}，p={P0N.get('p'):.3f}）。
其余六个臂（含 E、M5）在这三根轴上全部落在人类带内，**带内位置无法给出排序**。

## 三 逐题方向检验：四个假设全部落在随机水平

臂级中位数会被臂内变动抹平，所以再做逐题：每题两张文本，用四个假设各猜一次，与判者实际选择比对。
（判读单元 {D2['pooled'][HYP[0]]['n']} 个，来自 {len(D2['variant_wins'])} 个正反双版本包。）

{t_hyp()}

**四根假设的命中率是 49%–51%，精确 p 全部 ≥0.92。** 这是"完全没有信号"，不是"信号弱"：
如果判者真的在按修饰密度选，H1（选更少）或 H4（选更接近人类中位）至少应有一个显著高于 50%。
→ **"修饰密度"是判者事后给出的理由，不是他们实际使用的判据。** 项目 §二十 把它当成主轴去造 M5，
结果 M5 = 59%，与 E 无差别——现在知道原因了：那根轴在逐题层面没有预测力。

## 四 为什么必然如此：同对内的差异只有人类自然变异的这个比例

{t_gap()}

判者每一次要做的，是在**两张都落在同一条人类带里、密度差为人类自然变异的一小部分**的文本之间选一张。
在这种条件下，任何基于密度的判据都接近掷硬币——除非某一端明显出带（P0 就是那唯一一端）。

## 五 与我上一轮预测对答案（M4 §三）

{t_packets()}

- **P1（M3 带外轴数 ≥ E，判据不把 P0 排最后）：成立。** M3 = 3 根（逗号/句、D、stance）> E = 2 根；P0 与 E 并列 2 根。
- **P2（若 M3 胜 ≤3/16 则负面清单假说成立）：前提不成立，我要修正自己的口径。**
  你们实际跑到 **{K3}/{N3} = {K3/N3:.1%}**（不是我预测里写死的 n=16）。n={N3} 的临界域是 ≤{LO3} 或 ≥{HI3}，
  所以这个结果是**未检出**（p={D2['variant_wins']['r16m3']['p']:.3f}），既不能支持也不能否定负面清单假说。
  我在 `M4-预测与结构` 里把阈值写死在 n=16，是**自己的预测口径错误**——预测应当写成"按实际 n 的临界域"。
  若真实胜率 30%，n={N3} 的功效只有 {power(0.30, N3):.2f}，要把它压到显著需要 **n≈{next(n for n in range(16, 200) if power(0.30, n) >= 0.8)}**。
- **P3（判据不能当裁决）：仍然成立**，而且是本轮更强的版本——**连判者自己说的那根轴也不能当裁决**。

## 六 三条可执行的结论

> ⚠️ **2026-12-02 00:40 加注（本卡修订未完成，先挂旗）**：本节第 1 条措辞过强。
> 主线 `PROGRESS.md` §26.2 用**连续距离**（七轴复合 \\|Δ均z\\| 分箱，n=144 次判读）给出：
> `\\|Δ均z\\| ≥ 0.45` 时逐题命中 **71.9%（57 题，p=0.001）**，`< 0.15` 时 39.7%（p=0.148）。
> 本节四个假设测的是**单轴原始密度**（明喻/「的」的绝对值），不是复合距离，两者不矛盾。
> 正确表述应是：**带内单轴密度无排序力；七轴复合距离在 \\|Δ均z\\|≈0.45 以上可当"出格探测器"，仍不能当排序器。**
> 修订动作见 `协作/接管卡/接管卡-analysis_ext-2026-12-02.md` §4 第 1 条。

1. **不要再用任何"密度"轴当 DV**（含新提的修饰密度族）。它们在带内无排序力，逐题无预测力，且带下界为 0 者无法惩罚"过少"。
2. **判者理由 ≠ 判者判据。** 自由文本里的"比喻密集"是合理化叙事；把它当线索去造臂，会稳定地产出"无差别"（M5 = 59%）。
   要抓判据，只能用**逐题预测检验**（本轮的方法），不能靠读理由。
3. **平台是真的，而且有量化解释**：E 周围六个臂的密度差在同一人类带内、规模是人类自然变异的 {st.median(GAPS['de'])/math.log(HB['de'][1]/HB['de'][0]):.0%}（「的」）与 {st.median(GAPS['sim']):.3f}（明喻，绝对 log 值）。
   在这台仪器的分辨率下，"再调一点提示词"本来就不可测。

## 七 局限与撤回

1. 逐题检验里的"人类中位"是全体窗的中位，未按场景对齐；若某场景天然更朴素，H2/H4 会被稀释。这不影响 H1/H3（只比两张文本的相对大小）。
2. 四个假设都不是判者可能的真实判据（真实判据未知），所以"命中率 50%"只否定了这四根，不否定全部密度类统计。
3. 我本轮**再次修正了 M4 的预测口径**（写死 n=16 是错的，应按实际 n 的临界域）；预测的事实部分仍然成立。
4. `aa`（叠字修饰）这根轴在人类里几乎为 0，臂却在 3–12，属于"人类带下界为 0 的反向盲点"，本轮未做进一步检验。
"""

(HERE / "M6-装饰轴检验.md").write_text(doc, encoding="utf-8")
print(f"写入 M6-装饰轴检验.md ({len(doc)} 字符)")
print("临界 n=26:", crit(26), "P(M3≤8|26)=", round(sum(C(26, i) for i in range(9)) / 2 ** 26, 4))
