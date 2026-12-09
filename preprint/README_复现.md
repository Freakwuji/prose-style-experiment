# README · 复现（B 线·判官侧预印本包）

本目录是论文的一次性快照。**所有数字都能从 `results/*.json` 的逐次判定记录重算**，不需要联系我们。

## 三步复现

```bash
# 1) 跨进程一致性：派生量可复现（最快的一道闸）
python -X utf8 code/qq_repro_check.py feat

# 2) 从逐次判定原始记录重算 Δ 与两种 95%CI（篇聚类 / 双向聚类，n_boot=8000, seed=0）
python -X utf8 code/qq_recompute_all.py     # 产出 results/ci_canonical.json

# 3) 正文每个数字必须能在 results/*.json 找到（13 项，含表 5 的 2 ✅/13 ❌/5 其他 计数）
python -X utf8 code/check_paper.py
```

## 包内文件

| 文件 | 内容 | 是否脚本生成 |
|---|---|---|
| `main.md` | 正文（英文标题/摘要、§9 结论与展望、参考文献 17 条） | 否（正文手写，数字受 `check_paper.py` 约束） |
| `tables.md` | 表 1–5 | **是**（`code/qq_paper_tables.py`，禁手改） |
| `appendix.md` | P163 附录：全 120 篇逐篇表 + 改写项频次表 + 口径警告 | **是**（`code/qq_p163_examples.py`） |
| `fig1_forest.png` / `.txt` | 主图与其数值 | **是**（`code/qq_fig_forest.py`） |
| `zenodo_metadata.json` | 著录项 | **是**（`code/qq_preprint_pack.py`） |
| `md5.txt` | 上面每个文件的校验和 | **是** |
| `PLACEHOLDERS.md` | 上传前必须替换的占位符 | **是** |

## 原始记录在哪

- 主批八档：`results/qq_p153_rank5.json`、`qq_p154_items20.json`、`qq_p155_xauthor.json`、`qq_p158_abs.json`、
  `qq_p159_abs.json`、`qq_p161_abs.json`、`qq_p162_abs.json`、`qq_p163_abs.json`（19 200 次判定）
- 附加：`qq_p151_xmodel_qwenflash.json`（240）、`qq_p157_2afc.json`（240）、`qq_p165_pilot_qwenflash.json`（600）
- 每条记录含批/族/篇/条件/顺序（MH/HM）/窗/所选项

## 不随包分发的东西

人类参照片段因版权**不再分发原文**，只发派生量与指纹（`results/sample_sha256.json`）。若需核对特定条目，
可在同版本文本上复算七轴指纹后比对。

## 边界（读之前先看）

单判官（`deepseek-flash`）；无跨判官稳健性；**无等强度对照臂** ⇒ C 的独立贡献不可识别；
最强臂（P163）是**复合操纵**（喻体通用化 ＋ 不可分离的语义贴切度下降）⇒ 只写「套话化喻体的效应」。
完整清单见正文 §6（12 条局限）与 §8（能主张/不能主张逐条）。
