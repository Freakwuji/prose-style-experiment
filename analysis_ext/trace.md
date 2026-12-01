# trace.md — 数字溯源（硬约束 #18）

本文件回答：`M-结论.md` 里每个数字从哪来、用什么命令重算、有没有改过判据。

## 一 生成链

```
corpus_pools.json ─┐
liucixin.md ───────┼→ m_ext.py ─→ out/m_ext.json ─→ render_report.py ─→ M-结论.md
results/samples_* ─┘              (全部数值的唯一来源)
```

| 环节 | 文件 | 命令 | 出口 |
|---|---|---|---|
| 人类池 + 臂特征 + bootstrap | `analysis_ext/m_ext.py` | `python analysis_ext/m_ext.py` | exit 0；`out/m_ext.json` sha16 `75B8C545C27CF3C5` |
| 逐样本明细 | 同上 | 同上 | `out/m_ext_rows.json` sha16 `A0F85D743670BE5B` |
| 报告渲染 | `analysis_ext/render_report.py` | `python analysis_ext/render_report.py` | `M-结论.md` |
| 运行日志 | — | `python analysis_ext/m_ext.py 2>out/stderr_warnings.log \| Tee-Object out/m_ext_run.log` | `m_ext_run.log` sha16 `286E82EBB42783A5` |

**确定性**：同 seed（20261201）连跑两次，`m_ext.json` sha16 均为 `75B8C545C27CF3C5`，已比对。

## 二 数字 → 字段对照

| `M-结论.md` 里的数字 | json 字段 | 说明 |
|---|---|---|
| 人类窗 1084 篇、中位 807、P10–P90 714–997、最长 1220 | `human.n` / `len_med` / `len_p10` / `len_p90` / `len_max` | `author_windows(hold_out_nums) + load_hexie()` |
| 人类各轴中位与带 | `human.pop_median.{raw,trunc}` / `human.band_p10_p90` | 与 `code/measure_batch.py::human_band()` 同源同口径 |
| 人类假批次带外轴数（n=4/6/8/10/14） | `human_selfband.outband_count_raw.<n>` / `…_trunc.<n>` | B=2000 次无放回抽样，`np.random.default_rng(20261201)` |
| 各臂带外轴（raw / 截断） | `arms.<臂>.out_band` / `out_band_trunc` / `n_out` / `n_out_trunc` | 中位 vs 人类 P10–P90 |
| 各臂 n、字数中位、每场景重复 | `arms.<臂>.n` / `chars_median` / `reps_per_scene` | `reps_per_scene` 暴露出 R12/R13 的格子不齐 |
| 比值带 P5–P95（按 n） | `ratio_band_p5_p95.{raw,trunc}.<n>.<轴>` | 人类假批次"中位/总体中位"的 5% 与 95% 分位 |
| 排序（四种条件） | `rank."<长度>|<是否含字数>".<臂>` | `<长度>` ∈ {raw, trunc}；scope ∈ {all, no_chars} |
| 各轴比值 | `rank.*.<臂>.dev.<轴>` | `median(臂)/median(人类)` |

## 三 判据与阈值改动史（哪根线在什么时候动过）

| 时间 | 改动 | 影响 | 是否已标 exploratory |
|---|---|---|---|
| 19:40 | 写 M0：带=P10–P90、比值带=P5–P95(n=6,8)、白名单 8 批、B=2000 | — | 预注册 |
| 19:55 | 臂名解析修正（`a-combat-r1`），按 (批,臂) 分组 | v1 的跨臂混算作废，9 臂 | 是（M0 §五 #1） |
| 20:05 | 比值带按各臂 n 匹配（4/6/8/10/14，替代固定 n=6） | 小 n 臂不再被苛待 | 是（#2） |
| 20:10 | 增加「剔除字数」条件并列报 | 字数被认定为单位错误 | 是（#3） |

**没有动过的**：人类带的定义（P10–P90）、轴的定义（10 轴，全用 `measure_batch.axes`）、人类池的构成。这三项从预注册到交付一字未改。

## 四 已知噪声与未验证项

1. **stderr 有 numpy `RuntimeWarning: Degrees of freedom <= 0`**：发生在 `import`/`load_humans()` 阶段（早于 `[load]` 打印），来自 `run_batch.author_windows` / `load_hexie` 对极短窗的计算，**不是本脚本引入**。已核：`m_ext_rows.json` 里 9 臂 60 份 × 10 轴**无 NaN**（`12` §六 的核查脚本同口径）。未修（属主项目代码，越界）。
   `python` 本身退出码 0；PowerShell 把 native stderr 当错误显示，出现 `[exit code: 1]` 时那是显示层，不是脚本失败（§一 已用 `$LASTEXITCODE` 核为 0）。
2. **`m_ext_rows.json` 的 `D` 轴**：`delta()` 依赖 `corpus_pools.json` 的 `Q0` 池，vocab 只有 60 词——这是主项目既有配置，我没有替换，但**D 的可比性应以此为前提**（换成全词表会变）。
3. **未做人评**：本切片全部是数值层，`M-结论` §六.3 已声明。
4. **截断切段落**：`TRUNC=1000` 无段落边界保护，已记入 §六.5。
5. **样本未冻结 sha**：臂样本由主项目生成与管理，我只读；如需冻结应在其 `results/` 侧做，我没有在他们的目录里写 `sha256` 清单。

## 六 第二/三轮（M-2 ～ M-6）生成链

| 环节 | 命令 | 出口 |
|---|---|---|
| 检出限 / 同 n 重采样 / p12 判者 | `python analysis_ext\m_next.py` | `out/m_next.json` sha16 `219160531D6AD11B`（重跑一致） |
| 比值判据 MDE / 位置偏置 / 功效 | `python analysis_ext\m_valid.py` | `out/m_valid.json` sha16 `7900AA0A5F26B20A`（重跑一致） |
| P0 / M1 / M2 / M3 测轴 | `python analysis_ext\m_arm3.py` | `out/m_arm3.json` sha16 `E7A674925C63B3B1`（加入 M3 后重写） |
| 结构分辨力 + 前瞻预测 | `python analysis_ext\render_m4.py` | `M4-预测与结构.md`、`out/m_struct.json` |
| E-vs-F 题包 + 分配表 | `python analysis_ext\m_packet.py` | `out/packet_ef/`（8 txt + `key.json`）、`out/m_packet.json` sha16 `EB163ED2E29A8A33`、`key.json` sha16 `9E113E9869348580`、`M5-流程决定.md` |
| 渲染 | `python analysis_ext\render_m2.py`；`render_m3.py`；`render_m4.py` | `M2-结论.md`、`M3-结论.md`、`M4-预测与结构.md`、`M-决策.md` |
| 流程门 | `python analysis_ext\check_process.py` | stdout；退出码 = 命中数（C1–C6；2026-12-01 20:16 运行为 22） |

流程门的两处改版（都因主项目换了协议）：

- **C5 改为「偏置可估计」而非「必须有对照题」**：主项目从 p13 起改用正反双版本（`order`/`var_label`），
  偏置在配对内抵消，不再需要 K-vs-K 对照题。旧版 C5 会把这批包全部误报（10 条），新版只查两序是否均衡（降为 7 条）。
- **新增 C6「判读单元数」**：`_assign` 里各判者分到的题数之和 < 16 时报出。R14m1/R14m2/R15p0/R16m3 四个包都只有
  4 判者 × 2 题 = 8 单元，未达项目自定的 n≥16（n=8 时临界是 0/8 或 8/8）。

判据/口径改动（全部标 `exploratory`，逐条可查）：

1. **M-2 的检出限一开始算错了带**：用人类逐篇 P10–P90 带，而实际判据是比值带（假批次中位 P5–P95），两者差近一倍。
   `m_valid.py` 的 `mde_ratio()` 重算并覆盖；`M2-结论` §四.1 已记，`M-结论` 的对应数字以本表为准。
2. **比值带按各臂实际 n 匹配**（n ∈ 4/6/8/10/14），替代 M0 原定的固定 n=6/8。
3. **同 n 重采样**的 seed 由 `crc32(stem)` 派生（不用 `hash()`，避免 PYTHONHASHSEED 导致的不可复现）。
4. **P0/M1/M2 的解析**用 `^s(?P<scene>\d)(?P<arm>m1|m2|p0)$`，与第一轮的两种式样并存。
5. 判读数据（`evals/blind/*/ans_*.json`、`results/blind_keys/*.json`）**只读**；`results/`、`docs/`、`PROGRESS.md` 未改一个字节。

## 七 环境

- Python 3.12.10，numpy 2.4.6，Windows 11，`D:\My World\Study\项目\文风`
- 依赖主项目 `code/` 与 `refs/zenodo-24432833/`（只 import，不修改）
- 全部数据本地，无网络调用
