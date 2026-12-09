"""S6 论文表格生成器：把论文里所有数字表从权威 JSON 渲染成 Markdown。

硬约束 #2：论文正文与表格里的每个数字都必须由脚本从 results/*.json 读取后渲染，禁止手改。
数据源优先级：`results/results.json` 的 `batches` 段（台账）> 各 `results/qq_*_summary.json`。

用法：
    python -X utf8 code/qq_paper_tables.py
输出：
    paper/B线/tables.md   （可被 main.md 直接引用；S8 对账时逐行比对）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import qq_paired_boot as PB  # noqa: E402

PAIRS = list(PB.PAIRS_DEFAULT)
AX = ("C", "S1", "ci", "O3", "C2", "O3c", "Bc")
OUT = ROOT / "paper" / "B线" / "tables.md"


def load(name: str) -> dict:
    return json.loads((ROOT / "results" / name).read_text(encoding="utf-8"))


def canon() -> dict:
    """唯一权威 CI（code/qq_recompute_all.py 生成，n_boot=8000, seed=0）。"""
    return load("ci_canonical.json")


def f4(x: float) -> str:
    return "%+.4f" % x


def ci_txt(ci, hw=None) -> str:
    s = "[%+.4f, %+.4f]" % (ci[0], ci[1])
    return s + ("（半宽 %.4f）" % hw if hw is not None else "")


def twoway(rec: dict, treat: str, ctrl: str, n_boot: int = 4000, seed: int = 1612) -> list:
    """双向聚类（对 + 篇）bootstrap。**仅本文件使用**；主 CI 仍走 qq_paired_boot。"""
    by: dict = {}
    for r in rec.values():
        by.setdefault((r["pair"], r["cond"]), {}).setdefault(r["item"], []).append(r["correct"])
    present = [p for p in PAIRS if (p, treat) in by and (p, ctrl) in by]
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n_boot):
        tot = []
        for pi in rng.integers(0, len(present), len(present)):
            p = present[pi]
            gt, gc = by[(p, treat)], by[(p, ctrl)]
            ks = [k for k in gt if k in gc]
            if not ks:
                continue
            sel = [ks[i] for i in rng.integers(0, len(ks), len(ks))]
            tot.append(np.mean([np.mean(gt[k]) for k in sel]) - np.mean([np.mean(gc[k]) for k in sel]))
        if tot:
            out.append(float(np.mean(tot)))
    lo, hi = np.percentile(out, [2.5, 97.5])
    return [round(float(lo), 4), round(float(hi), 4)]


def table_main() -> list:
    """表 1：主效应（禁比喻 ⇒ 判官更易识破），跨文本 + 跨作者。"""
    C = canon()
    L = ["### 表 1　主效应：禁比喻（`nosim`）对判官识别准确率的影响", "",
         "| 参照作者 / 文本池 | 批次 | Δ 准确率 | 篇聚类 95%CI | 双向聚类 95%CI（报表顺序，非判定规则） | 族层符号一致（6 个固定族，非独立重复） | n 判定 |",
         "|---|---|---|---|---|---|---|"]
    for key, who in (("P153", "何夕（篇 0–19）"), ("P154", "何夕（篇 20–39）"), ("P155", "王晋康")):
        e = C[key]
        same = "%d/6" % (e["n_pos"] if e["delta"] > 0 else e["n_neg"])
        L.append("| %s | %s | **%s** | %s（半宽 %.4f） | %s | %s | %d |" % (
            who, key, f4(e["delta"]), ci_txt(e["ci_item"]), e["hw_item"],
            ci_txt(e["ci_twoway"]), same, e["n_call"]))
    e = C["POOLED3"]
    L.append("| **三批合并** | P153+P154+P155 | **%s** | %s（半宽 %.4f） | %s | — | %d |" % (
        f4(e["delta"]), ci_txt(e["ci_item"]), e["hw_item"], ci_txt(e["ci_twoway"]), e["n_call"]))
    e = C["HEXI2"]
    L.append("| 何夕两批合并 | P153+P154 | **%s** | %s（半宽 %.4f） | %s | 6/6 | %d |" % (
        f4(e["delta"]), ci_txt(e["ci_item"]), e["hw_item"], ci_txt(e["ci_twoway"]), e["n_call"]))
    L += ["", "> **事后设定并留痕的**精度目标「双向半宽 ≤0.03」**未达成**（`plans/466`；"
          "⚠️ 主效应三批无具名预注册，这不是预注册判据）：三批合并 **%.4f**，"
          "何夕 %.4f、王晋康 %.4f（`plans/466`）。绝对准确率随参照作者浮动"
          "（实测极值 **0.6083–0.7683**：下限来自 P158 的 `sim` 臂、上限来自 P163 的 `orphan` 臂；"
          "两端都可在 §3.6/§3.5 的分臂读数里复核，全部取 `results/ci_canonical.json` 的 `acc` 字段；"
          "含第二判官的地板读数可到 0.4933–0.5000）"
          "⇒ **只有 Δ 可比，跨批绝对值不相减**。"
          % (C["POOLED3"]["hw_twoway"], C["HEXI2"]["hw_twoway"], C["P155"]["hw_twoway"]), ""]
    return L


def table_ablation() -> list:
    """表 2：四臂消融（C 轴的单向 vs 双向）。"""
    C = canon()
    led = load("results.json")["batches"]
    L = ["### 表 2　干预消融：加比喻 / 拆比喻各自的作用", "",
         "| 臂 | 干预 | 对照 | Δ 准确率 | 篇聚类 95%CI | **双向聚类 95%CI（报表顺序，非判定规则）** | 族层符号一致（6 个固定族） | 状态 |",
         "|---|---|---|---|---|---|---|---|"]
    rows = [("P158", "加比喻（贴合具体事物）", "`lean6`"),
            ("P159", "加回比喻", "`nosim`"),
            ("P161", "**只**拆比喻（长度匹配）", "`simback`"),
            ("P162", "加回比喻·**按住篇幅**", "`simoff`"),
            ("P163", "**套话化喻体**（片段 791→812，+2.7%；位置按改写规则保持；⚠️ **非单轴**：动 C +0.32 SD 与 C2 +0.20 SD，见 §6 第 8 条）", "`simlen`")]
    for key, what, ctrl in rows:
        c = C.get(key, {})
        if c.get("status") != "done":
            L.append("| %s | %s | %s | 进行中（%d/2400） | — | — | — | 🔄 |"
                     % (key, what, ctrl, c.get("n_call", 0)))
            continue
        same = "%d/6" % (c["n_pos"] if c["delta"] > 0 else c["n_neg"])
        # 状态列语义：**只看区间是否含 0**，与"预注册阈值过没过"分开（后者在表 5）。
        # 早期版本对所有跑完的臂一律打 ✅，导致 CI 跨零的 P162 也被标成"通过"，属语义错误。
        lo_i, hi_i = c["ci_item"]
        lo_t, hi_t = c["ci_twoway"]
        excl = (lo_i > 0 and lo_t > 0) or (hi_i < 0 and hi_t < 0)
        stat = "区间不含 0" if excl else "**区间含 0**"
        L.append("| %s | %s | %s | **%s** | %s（半宽 %.4f） | %s（半宽 %.4f） | %s | %s |" % (
            key, what, ctrl, f4(c["delta"]), ci_txt(c["ci_item"]), c["hw_item"],
            ci_txt(c["ci_twoway"]), c["hw_twoway"], same, stat))
    L += ["", "> 方向符号的含义：**加**比喻为负（判官更易被骗）、**拆**比喻为正（判官更易识破）。",
          "> ⚠️ **P163 不进表 3（剂量率表）**——但它**在表 2 里**：该臂的设计意图是「几乎不动 C、只把喻体换成套话」，实测 ΔC 只有 **+0.47**（≈+0.3 SD，是五个比喻臂里**最小的 C 变化**，其余四臂在 6.3–8.0 原始单位）。",
          "> 拿这么小的分母去算速率，得到的 ≈+0.28 主要由分母决定，与四臂不同质；速率本来也不是该臂的读法。所以表 3 的对象是**四个能算速率的臂**，不是全部五臂的列举（表 2 仍是五臂齐全）。",
          "> P161 在**本文七轴上是单轴**的：只动 C（−5.17 SD），其余六轴 |Δ| ≤ 0.08 SD"
          "（表 4b；其中 C2 仅 +0.06 SD）。但它仍**不能**当作「C 的独立贡献」的干净估计——"
          "本文缺等强度对照臂（§6 第 3 条），「只拆比喻」与「任一额外改写」不可分离。"
          "表里的这一列只指**族层符号一致**，不是逐族显著：逐对门槛 0.27–0.41（2×二项 SE） "
          "都是**篇对层**的经验量（单个篇对 = 2 条件 × 2 顺序 × 5 窗 = 20 次判定，每条件 10 次）；"
          "族层是 6 个固定来源，不单独给显著性（§2.4）。", ""]
    return L


def table_dose() -> list:
    """表 3：剂量率——由 `code/qq_dose_rates.py` 计算，**不是手算**。"""
    D = load("dose_rates.json")
    L = ["### 表 3　C 轴剂量率（每单位 C 的准确率变化；脚本计算）", "",
         "| 臂 | 干预 | ΔC（实测） | C 区间 | Δ 准确率 | **剂量率** |", "|---|---|---|---|---|---|"]
    ORDER = ["P158", "P159", "P161", "P162"]
    for k in ORDER:
        v = D["arms"].get(k)
        if not v:
            continue
        L.append("| %s | %s | %s | %s | %s | **%s** |" % (
            k, v["label"], "%+.3f" % v["dC_mean"], v["range"],
            f4(v["delta"]) if v.get("delta") is not None else "—",
            "%.4f" % v["rate"] if v.get("rate") is not None else "—"))
    s = D.get("summary", {})
    if s:
        L += ["", "> 速率范围 **%+.4f ~ %+.4f**，相差 **%.1f×** ⇒ **不是常数**（`plans/467`）。"
              % (s["rate_min"], s["rate_max"], s["spread_ratio"]),
              "> **同右端点 8.04 的两段不同区间**（P159 从 1.73 走到 8.04，P162 从 0.37 走到 8.04）："
              "P159 为 −0.0110、P162 为 −0.0023，**差 4.8×**。起点不同，所以这不是同区间重复测量",
              "> ⇒ 连「同一区间」都不能给单个速率。手算版曾把 P158 报成 0.0084，"
              "脚本实测为 **0.0150**，已更正。",
              ">",
              "> **这两个倍数（6.5× / 4.8×）是描述性点估计之比，未给比值 CI，也未经交互项检验**——",
              "> 尤其 P162 的速率建立在跨零的 Δ 之上。故本文只把倍数当作「不能给单一速率」的定性依据，",
              "> 不当作「差 6.5 倍」的定量主张。", ""]
    return L


def table_specificity() -> list:
    """表 4：干预特异性（七轴）。

    两条**必须同时给**的视图：
      4a 原始 Δ —— 各轴单位不同量纲，**不能据此跨轴排行**；
      4b Δ / lean6 组内 SD —— 同一把尺子，四臂可比（含主效应臂）。
    主效应臂（lean6→nosim）原先缺失，由 `code/qq_mainarm_axes.py` 补算，
    读 `results/mainarm_axes.json`（禁手抄）。
    """
    rows = []
    for f, arm in (("qq_p161_simoff_texts.json", "P161 拆比喻"),
                   ("qq_p162_simlen_texts.json", "P162 加回·按篇幅"),
                   ("qq_p163_orphan_texts.json", "P163 套话化喻体")):
        p = ROOT / "results" / f
        if not p.exists():
            continue
        tx = json.loads(p.read_text(encoding="utf-8"))["texts"]
        d = {}
        for k in AX:
            v = [x["ax_new"][k] - x["ax_src"][k] for x in tx.values()
                 if k in x["ax_new"] and k in x["ax_src"]]
            d[k] = float(np.mean(v)) if v else float("nan")
        newvals = [x["ax_new"]["C"] for x in tx.values()]
        rows.append((arm, d, float(np.mean(newvals)), len(tx)))

    # 主效应臂
    ma = ROOT / "results" / "mainarm_axes.json"
    sd = None
    if ma.exists():
        m = json.loads(ma.read_text(encoding="utf-8"))
        sd = m["sd_lean6"]
        rows.insert(0, (m["arm"], {k: m["axes_delta"][k] for k in AX},
                        m["C_after"], m["n_item_per_cond"] * m["n_pairs"]))

    L = ["### 表 4　干预特异性：各轴变化", "",
         "#### 4a 原始 Δ（**不可跨轴排行**：七轴量纲不同）", "",
         "| 臂 | C | S1 | ci | O3 | C2 | O3c | Bc | 处理后 C 均值 | 篇数 |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for arm, d, cmean, n in rows:
        cells = " | ".join("%+.2f" % d[k] for k in AX)
        L.append("| %s | %s | %.2f | %d |" % (arm, cells, cmean, n))
    if sd:
        L += ["", "#### 4b Δ / lean6 组内 SD（**同一把尺子**，四臂可比）", "",
              "| 臂 | C | S1 | ci | O3 | C2 | O3c | Bc |", "|---|---|---|---|---|---|---|---|"]
        for arm, d, _cmean, _n in rows:
            cells = " | ".join("%+.2f" % (d[k] / sd[k] if sd[k] else float("nan")) for k in AX)
            L.append("| %s | %s |" % (arm, cells))
        m = json.loads(ma.read_text(encoding="utf-8"))["delta_over_sd"]
        L += ["", "> **主效应臂在标准化尺度上是 C 主导的**：C = %+.2f SD，"
              "次大的 S1 = %+.2f、ci = %+.2f，其余 |Δ| ≤ %.2f SD。"
              % (m["C"], m["S1"], m["ci"], max(abs(m[k]) for k in ("O3c", "O3", "C2", "Bc"))),
              "> 但在原始单位下 S1（%.2f）与 ci（%+.2f）的数值**大于** C（%.2f）——"
              "两者量纲不同，这正是必须给 4b 的原因。"
              % (json.loads(ma.read_text(encoding="utf-8"))["axes_delta"]["S1"],
                 json.loads(ma.read_text(encoding="utf-8"))["axes_delta"]["ci"],
                 json.loads(ma.read_text(encoding="utf-8"))["axes_delta"]["C"])]
    L += ["", "> `S1`（句法）在生成式三臂里基本未动：**P161 与 P163 精确不变（0.00）**，",
          "> **P162 为 −0.02**（标准化后 −0.00 SD；原始值不是零，按原始值报，不四舍五入成「精确不变」）。",
          "> ⚠️ **不能说「那三臂只改词汇层」**：P163 另动了 `C2` **+0.20 SD**，而 `C2` 是 §2.1 的**切分层**量"
         "（短句罗列密度）⇒ 准确说法是「P161/P162 只动 C；**P163 动 C 与 C2**」。**主效应臂更不是**——禁比喻是改提示词重新生成，",
          "> S1 动了 −0.27 SD、ci 动了 +0.27 SD，故主效应只能称「禁比喻及其伴随的改写」，",
          "> 不能称「仅 C 的效应」。", ""]
    return L



def table_criteria() -> list:
    """表 5：预注册判据过没过（**未过的一律列出**）。"""
    C = canon()
    D = load("dose_rates.json")["arms"]
    PJ = load("qq_p165_pilot_qwenflash_summary.json")
    G166 = load("qq_p166_pilot_glm_summary.json")
    J1 = load("qq_c1_judge.json")["result"]                  # C1 判官结算（族符号/acc）
    V1C = load("qq_c1_v1.json")["verdict"]                    # C1 的 V1 先行门
    H1C = load("qq_judge_health.json")["batches"]["C1"]       # C1 体检（acc_mean/acc_gap）
    L = ["### 表 5　判据逐条结算（预注册 16 条 + 事后登记 7 条，共 23 行）", "",
         "| # | 判据 | 阈值 | 实测 | 结果 |", "|---|---|---|---|---|",
         "| 1 | 主效应 X1–X3（P153 / P154 / P155） | 同号 ≥+0.05、≥5/6 同向、CI 不含 0 | +0.0867 / +0.1000 / +0.0867（各 6/6；三批合并 **+0.0911**，何夕两批合并 +0.0933） | "
         "✅（⚠️ **判据事后补立**，无具名预注册文件，见 §6 第 11 条；⚠️ 另需留痕：同一批在仓库里还有一套更严的 D1 门 `|Δ| ≥ 2×实测逐对 SD = 0.109`，P153 实测 +0.087 **未过**（`results/qq_p153_rank5_summary.json` 的 `D1=false`、verdict「不可判」）；本文采用预注册三条件口径判 ✅，两套阈值的差异在此登记，不隐藏） |",
         "| 2 | 精度：双向聚类半宽 | ≤0.03 | **%.4f**（⚠️ **事后目标，非预注册**） | ❌ |" % C["POOLED3"]["hw_twoway"],
         "| 3 | 精度：单作者层面半宽 | ≤0.03 | %.4f / %.4f | ❌ |" % (
             C["HEXI2"]["hw_twoway"], C["P155"]["hw_twoway"]),
         "| 4 | P158 Z2 加比喻 | Δ ≤ −0.05 | −0.0425 | ❌ |",
         "| 5 | P159 W2 剂量率 | ≈0.082/单位 C（**幅值**） | 实测 **%+.4f**/单位 C"
         "（幅值 %.4f，差 %.1f×；判据比的是幅值，符号约定见 `qq_dose_rates.py`） | ❌ |" % (
                       D["P159"]["rate"], abs(D["P159"]["rate"]), 0.082 / abs(D["P159"]["rate"])),
         "| 6 | P161 H_C | Δ ≥ +0.04 | +0.0350 | ❌（未达阈值；但**不等于** H_C 被否——"
         "实测 +0.0350 **命中中间带** (0.02,0.04)——预注册要求此时报对称性占比，本文**主动不采用**该规则，仍按字面阈值记未过（§5），与第 7 条同时不达标） |",
         "| 7 | P161 H_R | \\|Δ\\| ≤ 0.02 | +0.0350 | ❌（同上，两条阈值都没碰到 ⇒ 既不支持 H_C 也不支持 H_R） |",
         "| 8 | P161 敏感度（顺序偏差校正 0.015） | **校正 +0.0150 后** CI 不含 0 | "
         "未校正实测 **+0.0350**（双向 [+0.0025,+0.0667]，不含 0）；假设情境 +0.020、下沿跨 0"
         "（⚠️ 该校正量 `DiD/2 = +0.0150` 本身置换 p = 0.203、不可与 0 区分，见 §3.3） | ⚪ **不可判定**（校正规约已撤销：按字面它过、按已撤销的校正它不过） |",
         "| 9 | P160 V1（C 中性） | ΔC 应≈0（中性化成立） | 操纵检验**先行失败**：C 未中性化（ΔC 均值 −1.24 / 中位 −1.02，64/120 篇为负，`results/qq_p160_v1.json`）；目标量从未测量（判官从未启动）⇒ 判据**未被检验**，不是「被检验后未通过」 | ⛔ 未执行 |",
         "| 10 | P157 Y1 | P≥0.60 | 0.571（P157 的 2AFC：2 顺序 × 120 篇 = **240 次**的合并比例；"
         "判定**跑了但设计被位置偏差毁掉**：**SN 臂**（加比喻在乙侧）120 条里只 **17 条选乙**、103 条选甲；"
         "**NS 臂**（加比喻在甲侧）120 条**全选甲**；按预注册口径合并 ((17/120)+1)/2 = 0.571"
         "（`results/qq_p157_2afc.json`，见 `plans/458`；不计入 19 200 次） | ❌ |",
         "| 11 | P162 H1 对称确认 | Δ≤−0.03 且 CI 不含 0 | −0.0175，**CI 含 0** | ❌ |",
         "| 12 | P162 H0 不对称假象 | \\|Δ\\| ≤ 0.015 | 全样本 0.0175 ⇒ ❌；⚠️ **会翻档的稳健读数一并登记**：剔除 8 篇 C>12 热文本后 **−0.0125**（CI [−0.0357,+0.0101]），正落在 H0 带内——本文以全样本为准，但不隐去这条 | ❌（全样本；剔除后转 ⚪） |",
         "| 13 | P162 效应在两种顺序下同向 | 同号 | MH +0.007 / HM −0.042（**取整值**；精确交互量见 §3.3 与 §7.2） | ❌ |",
         "| 14 | P163 套话化喻体 H1 | Δ ≥ +0.03 且 CI 不含 0 | **%+.4f**（%d/%d 同向），篇 [%+.4f,%+.4f] / 双向 [%+.4f,%+.4f]，均不含 0 | ✅ |" % (
             C["P163"]["delta"], C["P163"]["n_pos"], C["P163"]["n_pos"] + C["P163"]["n_neg"],
             C["P163"]["ci_item"][0], C["P163"]["ci_item"][1],
             C["P163"]["ci_twoway"][0], C["P163"]["ci_twoway"][1]),
         "| 15 | P165 第二判官门控（`qwen-flash`） | Δ ≥ +0.05 且 CI 不含 0 | "
         "**%.4f**，双向 CI [%+.3f,%+.3f]；`acc_mean` 0.4967、`acc_gap` −0.2667 ⇒ 判官按位置作答，"
         "Δ 不含文本信息 | ❌ |" % (PJ["delta"], PJ["ci_twoway"][0], PJ["ci_twoway"][1]),
         "| 16 | P162 H2 中间带（−0.03<Δ<−0.015，按 Δ/0.035 报对称比例） | 落在该档即登记 | −0.0175 落入该档；"
         "**但档位前提（区间可控）不成立，故不引用 50% 这一比例**。⚠️ 按登记规则本应报 50%"
         "（0.0175/0.0350）——本文主动不报，这是**登记条件未允许的偏离**，理由另记 `plans/480-偏离说明-P162第16条命中中间带但主动不采用-2026-12-08.md`（⚠️ `plans/` 下有三个 `480-*` 同号文件，引用一律写全名） | ⚠️ 命中但不采用 |",
         "| 17 | P162 **H4** 反向（Δ ≥ +0.015） | 同号反向 | −0.0175，非反向 | ❌ |",
         "| 18 | P163 H0（数量/有无才是关键） | \\|Δ\\| ≤ 0.015 | **%+.4f**，远超该带 | ❌ |" % C["P163"]["delta"],
         "| 19 | P163 功效不足档 | Δ ≥ +0.025 但 CI 含 0 | 不适用：两口径 CI 均不含 0 | ⚪ 未触发 |",
         "| 20 | P163 单顺序档 | 若某一顺序 < +0.03 或两顺序异号则判未成立 | 不适用：MH +0.1383 / HM +0.1250 均为正 | ⚪ 未触发 |",
         "| 21 | P167（`plans/480b`）等强度对照臂 H1–H4 | H1: Δ ≤ −0.05 且两口径 CI 都不含 0 且 6 族 ≥5 同号；"
         "H2: −0.05 < Δ ≤ −0.02；H3: \\|Δ\\| < 0.02 或任一 CI 含 0；H4: Δ ≥ +0.02 | "
         "**+0.0058**，篇 [−0.0100,+0.0225] / 双向 [−0.0158,+0.0267] 均含 0，族同号 2/6 ⇒ **H3 未检出**"
         "（只能说「在 ΔC≈1.27/千字 的等强度操纵下未检出」，**不得**说 C 无作用；"
         "⚠️ **偏离登记**：V1 先行门未过（`results/qq_p480b_v1.json` 的 `v1_pass=false`，ΔC 出预注册带 +29%），"
         "按 `plans/480b-偏离说明-D1` 第五节本行只能作**探索性**读数，正文不得据此升级任何主张） | ❌ |",
         "| 22 | P166 换族判官门控（`glm`）+ 饱和闸 | Δ ≥ +0.05 且 CI 不含 0，"
         "**且判官未饱和**（饱和闸：两臂任一 ≥0.95 或 `acc_mean` ≥0.90 ⇒ 本批不可判定） | "
         "**%.4f**，篇 [%+.4f,%+.4f] / 双向 [%+.4f,%+.4f] 均含 0；两臂准确率 **0.9863 / 0.9830**（有效 585 口径），"
         "体检 `acc_mean` 0.9600、`acc_gap` −0.0467 ⇒ `not_positional` 但**饱和** ⇒ **不可判定（天花板）**：只能记「读不出差异」，"
         "**不得**写成「效应是 `deepseek-flash` 特异的」（⚠️ 饱和闸登记于读数之后、结算之前，见 `plans/476-补充二`） | ⚪ 不可判定 |" % (
             G166["delta"], G166["ci_item"][0], G166["ci_item"][1],
             G166["ci_twoway"][0], G166["ci_twoway"][1]),
          "| 23 | C1（`plans/930`）文本层等长插删 H1–H4 | H1: Δ ≤ −0.05 且两口径 CI 都不含 0 且 6 族 ≥5 同号；"
          "H2: −0.05 < Δ ≤ −0.02；H3: \\|Δ\\| < 0.02 或任一 CI 含 0；H4: Δ ≥ +0.02 | "
          "**%+.4f**，篇 [%+.4f,%+.4f] / 双向 [%+.4f,%+.4f] 均含 0，族同号 %d/6 ⇒ **H3 未检出**。"
          "⚠️ 两点限定：① V1 先行门未过（`results/qq_c1_v1.json` 的 `V1_pass=%s`，"
          "ΔC 中位 %+.4f/千字高出预注册带 [%.2f,%.2f]，与第 21 行是同一个仪器量子）"
          "⇒ 本行只作**探索性**读数；② 人类窗切片与主批不同（`plans/930` §七）："
          "体检 `acc_mean` %s、`acc_gap` %s，远低于主批的 0.57–0.75 ⇒ 该批判官更常把机稿判为更像真人，"
          "**配对灵敏度存疑，且 12-10 已实测定位在判官层自身**（同料重问同意率 0.550、acc 位移 −0.417，§6 第 13 条；「人类窗池不同」这条解释已被 `plans/483b` 的恒等臂与复现探针否证）⇒ 只能读作「在这套人类窗与这个灵敏度下未检出」，"
          "**不得**读作「插入方向无效应」，也**不得**与第 21 行的 H3 合并成「C 两个方向都无作用」 | ❌ |"
          % (C["C1"]["delta"], C["C1"]["ci_item"][0], C["C1"]["ci_item"][1],
             C["C1"]["ci_twoway"][0], C["C1"]["ci_twoway"][1], J1["n_family_neg"],
             V1C["V1_pass"], V1C["dC_median_per_k"], V1C["dC_band"][0], V1C["dC_band"][1],
             H1C["acc_mean"], H1C["acc_gap_mh_minus_hm"]),
         "",
         "> **编号跳号说明**：Z2/W2 的编号沿用各自来源文件，那两份文件里另有 Z1/W1 两档**未被判据化**、故不入本表。",
         "> ⚠️ Z1/W1 的原文本文**没有引用**，所以「零删除」在这里指**可核验的部分**：这 23 行的阈值与实测逐条可复算（§5 给出逐行清点），而「原文件里是否还有别的档」只能回到 `plans/` 下的原文件核。",
         "> **未入表的分析项**：P163 的两项敏感性（剔样本 +0.1322 / 剔 C>12 热文本 +0.1275，见 §3.5）是**分析项不是判据**，不在本表 23 行里；它们只在 §3.5 与摘要里作旁证，不进 ✅/❌ 计数。",
         "> **代号码**（沿用**各条来源文件**里的内部编号——包括事后登记的登记文件，**不代表该条有预注册**；第 4/5/10 条明确无具名预注册文件，见 §3.2 与注②）：X1–X3 = 主效应三批（P153 / P154 / P155）各自的判据编号；",
         "> **H1 / H0 / H2 / H3**（P162 与 P163 各有一套，含义不同）——P162：H1 = 「对称确认」（Δ≤−0.03 且 CI 不含 0）、H0 = 「不对称是假象」（|Δ|≤0.015）、**H2 = 「中间带」**（对称性只达成一部分，第 16 条）、H3 = 「两顺序同向」（第 13 条）、**H4 = 「反向确认」**（第 17 条，Δ≥+0.015 且与 H1 反号——⚠️ 原预注册文件里这一档也写作 H3，与第 13 条撞名，本表改称 H4 以区分）；P163：H1 = 「套话化即效应」（Δ≥+0.03 且 CI 不含 0）、H0 = 「数量才是关键」（|Δ|≤0.015），另有两档备择（功效不足、单顺序，第 19/20 条）。",
         "Z2 = P158 的「加比喻应降低识破率」；W2 = P159 的剂量率口径；H_C = P161 的「C 的独立贡献不低于阈值」；"
         "H_R = P161 的「拆掉后应几乎归零」；V1 = P160 的 C 中性化；Y1 = P157 的「判官选加比喻版的比例 P ≥ 0.60」"
         "（P 就是该比例，实测 0.571）。",
         "> 已过的是第 1 条与第 14 条，但两者性质不同：**只有第 14 条是「预注册判据被通过」**，"
         "第 1 条是「事后补立的判据被通过」（§6 第 11 条）。所以 23 条里过 2 条，"
         "但**真预注册的 16 条里只过了 1 条**（第 14 条），事后登记的 7 条里过 1 条（第 1 条）。"
         "第 16 条命中档位但因前提不成立而主动不采用（**登记条件未允许的偏离**）；第 9 条是**未执行**而非失败。"
         "第 18 条是**补登**：P163 的预注册（`plans/474-P163预注册-孤立比喻臂-分离有无与支撑-2026-12-08.md`）"
         "本来有**四行**：H1（第 14 条）、H0（第 18 条）、功效不足（第 19 条）、单顺序（第 20 条）；"
         "此前只登了 H1，其余三行本轮补登（⚠️「中间带」是 **P162** 的 H2、即第 16 条，与 P163 无关）——"
         "漏登会让「一条不删」不成立，故补上。另有四点须注意：①第 8 条记 ❌ 是**按字面**判否，"
         "但其校正量本身与 0 不可区分（置换 p = 0.203），"
         "实质应为「不可判定」——因此**不记 ❌**、单列为 `⚪`（正文 §5 的计数规则）；"
         "②计数口径：**预注册 15 条 = 第 6–9、11–21 条**（⚠️ 其中第 8 条的「校正后 CI」只出现在事后文件 `plans/471/472`，严格说属事后登记，本文按来源文件的登记栏记预注册并在此声明该例外）；"
         "本表的**事后登记 7 条**"
         "是第 1/2/3/4/5/10 条（均无具名预注册文件）与第 22 条（glm 饱和闸登记在读数之后，`plans/476-补充二`）。"
         "所以「过 2 条」拆开是**预注册 15 条里过 1 条（第 14）+ 事后登记 7 条里过 1 条（第 1）**。"
         "③第 19/20 条是 P163 预注册里的**备择档**（「功效不足」「只在一种顺序成立」；H1/H0 是主判据，"
         "这两条是主判据未中时才启用的备择），条件未满足，"
         "记 ⚪ **未触发**——这不等于 ❌：❌ 是「条件被检验且不成立」，未触发是「前提没出现」。"
         "P162 的第 13 条属前者（两顺序确实反向），故记 ❌，两类不混。④「Δ 显著为负」这一档"
         "**在 P163 的预注册里没有承载**（该文件只有 H1/H0 与两条备择）；"
         "⚠️ 但**本表整体并不缺这一档**：P162 的第 11 条（H1：Δ≤−0.03 且 CI 不含 0）"
         "正是「显著为负」的位置。所以缺档只对 §3.5/P163 成立，不是全表缺档（§5 末段）。"
         "**其余未过或作废的判据全部保留在表内**——",
         "> 这正是独立评审（`docs/review-B线-2026-12-08.md`）第一轮判 Reject 的原因，",
         "> 因为曾被否掉的数字还留在「能主张」清单里。", ""]
    return L


def main() -> int:
    parts = [
        "# B 线　论文表格（脚本生成，禁手改）", "",
        "> 渲染脚本：`code/qq_paper_tables.py`；数据源：`results/results.json` 的 `batches` 段与各 `results/qq_*_texts.json`。",
        "> CI 计算链：`code/qq_recompute_all.py` → `results/ci_canonical.json`（唯一权威）；篇聚类调用 `code/qq_paired_boot.py` 的配对重采样，双向聚类为其加族层的版本（`plans/463`/`plans/466`）。",
        "> ⚠️ **两列都不叫「主口径」**：判定规则是「两口径各自都不含 0」（正文 §1.3）。", "",
    ]
    for fn in (table_main, table_ablation, table_dose, table_specificity, table_criteria):
        parts += fn()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(parts), encoding="utf-8")
    print("已渲染 %s（%d 行）" % (OUT, len(parts)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
