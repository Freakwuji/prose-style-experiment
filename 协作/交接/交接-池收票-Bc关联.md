# 交接卡 · 池收票 + Bc×人评关联检验

- **承接会话**：`session-31ac4db1-5cb4-4530-ae27-361ef6ed733b`（「文风分析扩展」，root 会话）
- **发起**：辅助侧（lead 会话，2026-12-03 19:0x）
- **状态**：已交接、占位中。本卡自足，承接方不必读本会话历史。
- **仓库**：`D:\My World\Study\项目\文风`（git 远端 `Freakwuji/prose-style-experiment`，分支 `main`）
- **工期**：外部事件驱动（等票），不是工时驱动。票没来就不出数。

## 1 你要交付什么

一条结论 + 一份回执，针对这个预注册问题：

> **池里人评会不会在「Bc 高的组」上更容易挑出机器？**
> H1：Spearman ρ(Bc, 机器被选比例) **< 0**（Bc 指示人味）；
> H0：ρ ≥ 0（Bc 不指示人味，或方向相反）。

预注册条款写在 `plans/91` §4，**不得改**：只报 ρ 与 4000 次置换 p，不做「显著/不显著」二分；
n≥6 票的组不足 8 个时**拒答**，不许硬算。

## 2 现状快照（交接时）

| 项 | 值 |
|---|---|
| 池页 | `https://uniform-porpoise-d3eeynv71aaeb6f-1547367092.tcloudbaseapp.com/eval/pool/`（200 组 / 200 题，随机 6–10 组/次） |
| 池票 | **0 票**（`select count(*) from eval_answers where tag='pool'`） |
| h7 票 | 0 票（另线，不归你） |
| 已就绪工具 | `code/pool_bc_vs_votes.py`（关联检验）、`code/pool_report.py`（装置级胜率 + `--defects`）、`code/defect_axes.py`（六轴） |
| 参考提交 | `d98e48d`（N15 对照件入库）、`1ac0825`（压 Bc 负结果）、`93f7a79`（诊断轴落地） |

数据库访问（CloudBase env `uniform-porpoise-d3eeynv71aaeb6f`）：

```
cmd /c "tcb db execute --sql \"select count(*) from eval_answers where tag='pool'\""
```

或直接用 `code/make_board.py` 里的 `rows_of(sql)`（返回 list[dict]，**不要**用会返回 dict 的 `run_sql`）。

## 3 五步

1. **确认票况**：`python -X utf8 code/pool_bc_vs_votes.py`（0 票时它会自己拒答并打印下一步）。
2. **票到 ≥8 组**后跑 `python -X utf8 code/pool_bc_vs_votes.py --json` → `results/pool_bc_votes.json`。
3. **同时跑装置级读数**：`python -X utf8 code/pool_report.py --json --defects`（胜率 + Bc/Dc 诊断列）。
4. **写回执**：`协作/交接/交接-池收票-回执.md`，含：票数、可用组数、ρ、置换 p、按装置的 ρ、你的读数建议（H1/H0/样本不足）。
5. **提交**：只 add 你自己的路径（见 §4），push 后确认 `X..Y HEAD -> main`。

## 4 写范围与禁改清单（防撞车）

**你只写**：
- `results/pool_bc_votes.json`
- `results/pool_report.json`（若跑了 `--json`）
- `协作/交接/交接-池收票-回执.md`

**只读、禁改**：`plans/00-goal.md`、`code/gate_axes.py`、`results/gate.json`、`code/aux_*.py`（判者线）、
`results/pool_200/`、`results/pool_index.json`、`cloudbase/`、`plans/8x–9x`（本会话与主会话的分区）。
**禁提交**：`_r*.log`、`results/_r14*.log`、`cloudbase/cloudbaserc.json`、`code/program_r53.py.bak-route`、
`docs/判者复核-R101缺陷-2026-12-03.md`、`results/human670_rows.json`、`results/_pool_gen.log`。

并发纪律：仓库里两个会话同时写文件**没有冲突检测**；`git add` 只加上面三个路径，绝不 `-A`。

## 5 验收

- [ ] `results/pool_bc_votes.json` 存在，且 `n_groups`、`spearman`、`perm_p`、`points` 齐备；
- [ ] 回执里写明票数、可用组数、H1/H0/拒答三选一的判断，以及为什么；
- [ ] 若拒答，写明「还差几组、票怎么进」；
- [ ] 输出里 Bc 数字一律标「诊断，不参与判决」；
- [ ] push 有 `X..Y HEAD -> main` 回显。

## 6 背景一句话

Bc（无主小句，每千汉字）在本项目装置上是刘慈欣的 2.4–2.7 倍（`plans/90` §3），但它当判据会误伤真人 3.3%、
压到不误伤时又对最差装置 R101 失效——所以它被定为**诊断轴**，不参与判决。
这个关联检验要回答的正是：这条诊断轴到底指不指示「人味」。

## 7 接力范式（2026-12-03 19:1x 起生效）

本仓库新增**会话接力板** `协作/接力.md`：两个会话之间不再靠口头交接，任务只在看板流转。
你是任务板上的 **T1（@s31）**。

**开工先做两件事**：

```
python -X utf8 code/relay.py list --who s31
```

- 有指派给你、状态「待领取」、触发条件满足的任务 → `python -X utf8 code/relay.py claim T1` → 干活 → `done T1 --commit <短sha>`。
- 触发条件不满足（票不够）→ 只回一行说明，不要提前开工。

**给自己挂巡检**（DSH 根会话之间不能互发消息，「自动读文件」靠定时唤醒）：
在你的会话里建一个 scheduled 任务，目标 `this_session`，节奏建议每天 09:07 / 12:07 / 15:07 / 18:07 / 21:07，
提示词：

> 接力巡检：读 `D:\My World\Study\项目\文风\协作\接力.md`，跑 `python -X utf8 code/relay.py list --who s31`。
> 有可做任务就 claim → 执行 → done → push（只 add 任务写范围内的路径）；触发条件不满足就只回一行卡在哪里；
> 没有待办就只回一行「s31 无待办」。不要碰 `plans/00-goal.md`、`code/gate_axes.py`、`results/gate.json`、`code/aux_*.py`。

**给 lead 派活**：`python -X utf8 code/relay.py add "标题" --who lead --trigger "…" --accept "…" --write "…"`。
写范围务必写清，两个会话同时写同一文件没有冲突检测。
