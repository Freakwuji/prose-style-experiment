# README · 复现（B 线·判官侧预印本包）





> **代码与逐次判定原始记录：[REPO_URL]，tag `[TAG]`**（与本预印本同版）。


> 本包（Zenodo）只含成品文件，**不含 `code/` 与 `results/`**；下面三步须在仓库根目录执行。


>


> ⚠️ **两处预期内的失败，不是复现失败**：①`[REPO_URL]`/`[TAG]` 待作者填（仓库转公开后同批填）；


> ②`verify_all` 的 `key 护卫` 需要 `~/.dsh/.credentials.yaml` 里的 `WHU_ACTIVITY_API_KEY`，


> **没有凭据时该闸必红**，判据是其余 **20** 道闸——它们全绿即复现成立。


>


> ⚠️ **可复核到哪一层**：统计层（Δ / 两种 95%CI / 符号 / 族层一致性）可由 `records` 逐位重算；


> **判官行为层**（判官当时回的是什么、解析有没有吃掉内容）在八批主设计上**不可复核**——


> 原始响应当时未落盘，逐文件登记在 `docs/判官原文不可复核登记.md`，由 `code/qq_raw_guard.py`


> （第 18 道闸）机器执行；P165/P166/P167 三批带 `raw_head`，可直接复核。


> 新批次一律走 `code/qq_asklog.py` 落盘原文，缺口不会再增加。





## 三步复现





```bash


git clone [REPO_URL] && git checkout [TAG]      # 先取仓库，再在仓库根目录执行


python -X utf8 code/qq_repro_check.py feat      # 1) 跨进程一致性：派生量可复现（最快一道闸）


python -X utf8 code/qq_recompute_all.py         # 2) 从逐次判定重算 Δ 与两种 95%CI（n_boot=8000, seed=0）


python -X utf8 code/check_paper.py              # 3) 正文每个数字须能在 results/*.json 找到（15 项）


```





**或者一条命令跑完全部闸门**（推荐；顺序已按依赖排好，退出码 = 失败闸门数）：





```bash


python -X utf8 code/verify_all.py          # 全量（含文献实访，约 7 分钟）


python -X utf8 code/verify_all.py --fast   # 跳过需联网的文献实访


```





它依次做 **22 道闸**：重算权威 CI → 渲染表 1–5 → 判官体检 → 文本对账 → 结构闸门 → 预印本重建 → 预印本一致性 → §8 自证 → key 护卫 → 文档口径 → 引用存在 → plans 引用 → 小数溯源 → §8 禁令 → A线引用 → 聚合守恒 → 主张有臂 → 原文可核 → 插删自查 → 行尾卫生 → 清单口径 → 文献实访（可选），


日志写到 `_agent/runs/<日期>-verify/`。





## 包内文件





| 文件 | 内容 | 是否脚本生成 |


|---|---|---|


| `main.md` | 正文（英文标题/摘要、§9 结论与展望、参考文献 17 条） | 否（正文手写，数字受 `check_paper.py` 约束） |


| `tables.md` | 表 1–5 | **是**（`code/qq_paper_tables.py`，禁手改） |


| `appendix_p163_replacements.md` | P163 附录：全 120 篇逐篇表 + 改写项频次表 + 口径警告 | **是**（`code/qq_p163_examples.py`） |


| `fig1_forest.png` / `.txt` | 主图与其数值 | **是**（`code/qq_fig_forest.py`） |


| `zenodo_metadata.json` | 著录项（人读版，含判据要求的全部字段；**上传请用下一行 payload**） | **是**（`code/qq_preprint_pack.py`） |


| `zenodo_deposit_payload.json` | 上传用 payload（纯 Zenodo 合法字段） | **是** |


| `md5.txt` | 上面每个内容文件的校验和 | **是** |


| `PLACEHOLDERS.md` | 上传前必须替换的占位符 | **是** |





## 原始记录在哪（仓库内）





- 主批八档：`results/qq_p153_rank5.json`、`qq_p154_items20.json`、`qq_p155_xauthor.json`、`qq_p158_abs.json`、


  `qq_p159_abs.json`、`qq_p161_abs.json`、`qq_p162_abs.json`、`qq_p163_abs.json`（19 200 次判定）


- 附加：`qq_p151_xmodel_qwenflash.json`（240）、`qq_p157_2afc.json`（240）、


  `qq_p165_pilot_qwenflash.json`（600）、`qq_p166_pilot_glm.json`（600）、


  `qq_p167_p480b.json`（2 400，等强度对照臂·删除方向）、


  `qq_c1_judge.json`（1 680，文本层等长插删·插入方向，`plans/930`）


- `qq_c1_calib.json`——483b 三臂校准批 360 次（仪器读数，不进效应量；本批按预注册第五节**作废**）
- `qq_p161_replay.json`——主批记录原样重问 60 次（时间复现探针，§6 第 13 条）
- 合计 **27 780 次**（19 200 + 240 + 240 + 600 + 600 + 2 400 + 1 680 + 360 + 60 + 2 400），与正文 §2.2 的总量同口径；其中 2 820 次是仪器校准/探针/同装配复问，只用于说明判官层可信度


- 每条记录含批/族/篇/条件/顺序（MH/HM）/窗/所选项；


  P165 起（含 P166 / P167 / C1）另存判官原始响应前缀 `raw_head`，可核到判官行为层





## 不随包分发的东西





人类参照片段因版权**不再分发原文**，只发派生量与文件指纹（`results/sample_sha256.json`，


12 个文件的 SHA-256 前 16 位 = 11 个 `results/*.json` + `docs/literature.json`，以文件内 `frozen_at` 为准）。若需核对特定条目，可在同版本文本上


复算七轴指纹后比对。





## 边界（读之前先看）





单判官（`deepseek-flash`）；无跨判官稳健性；等强度对照臂**试过两个方向都未检出**（P167 删除方向 +0.0058、C1 插入方向 −0.0024，两向各带限定）⇒ C 的独立贡献仍不可识别；


最强臂（P163）是**复合操纵**（喻体通用化 ＋ 不可分离的语义贴切度下降）⇒ 只写「套话化喻体的效应」。


正文 §6 有 **12 条**局限、§8 是「能主张/不能主张」逐条；`docs/外审摘要-两页.md` 的八条是这 12 条的摘录


（§6-1 已在正文 §6 第 1 条与前言带过、不重复列；未单列 §6-2 非单轴、§6-7 剂量率、§6-12 2AFC 边界）。


正文里 `../plans/480b-…md` 的链接指向仓库 `plans/`（本包不含），离线读时请按 README 顶部地址取仓库。


