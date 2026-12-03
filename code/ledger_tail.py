# -*- coding: utf-8 -*-
"""plans/172 的定性章节（算子表/失败清单/不可伪造清单/接手须知）。

独立成模块，供 `ledger_page.py --write` 每次重新生成文档时一并追加，
避免「重跑一次就把手写章节冲掉」。
"""

TAIL = """
## 7. 可用算子（都经过 ≥12 篇实测）

| 算子 | 作用 | 位置 | 代价 |
|---|---|---|---|
| `merge(t, 36, 2.8)` | 段内合句，抬句长 | `code/pipeline_v4.py::merge_para` | 无（不改字） |
| `cap_run(t, 85)` | 超长句在最近逗号处断句 | `code/anaphora_ops.py::cap_run` | 无 |
| 内容层改写（LLM） | 定段落 ≈55 字 | `results/content_out_*.json` | 每篇一次调用；事实保真 1.000 |
| `psplit(t, L)` | 按句末标点重排段长 | `code/humanize_ops.py` | 切段后可能留行尾逗号，需 `tidy` |
| `zero_subject.merge_zero` | 同主语相邻句合并 | `code/zero_subject.py` | 每篇只能修 ~0.5 处，**不推荐** |

## 8. 已证失败（不要重做）

| 尝试 | 结果 | 证据 |
|---|---|---|
| 删逗号降标点密度 | 密度到位但**产病句**（"铺展到边框尽头边缘发脆"） | R272 / `results/humanize.json` |
| 回指复读算子 | 拆人名（周德海→德海）、four_gram 只 0.011→0.012 | R276 / `results/humanize_v3.json` 讨论 |
| 复制片段抬复读 | 读如口吃、最多 0.012（人 0.014） | R278 |
| 让模型"重写成长句" | 5/12 实为纯标点搬运，段长反被焊到 221 | R289 / `results/rewrite_audit.json` |
| 零主语合并 | 每篇 0.5 处，指纹不动 | R282 / `results/zero_subject.json` |
| 组合配方骗判官 | 0/36；判官先删线索再判仍抓 | R252 / `results/judge_combo.json` |
| 形式轻改骗判官 | 0/18，且 18/18 反向指认原文 | R256–R260 / `results/judge_form.json` |
| 句序剂量（k=1） | 0/6，单处邻句交换即被识别 | `results/judge_form.json::dose` |

## 9. 不可伪造清单（本系列的硬边界）

1. **标点密度**：人类 0.126、机器 0.170（AUC 0.889）。不删字就降不下来；删了就是病句。
2. **词句复读**：人类 0.0135、机器 0.0021（AUC 0.094）。人类的高复读来自**整本书的用词惯性**，
   局部注入只会变成口吃（三次独立失败）。
3. **判官的"原文记忆"**：配对模式下判官本质是出版文本检测器（36/36 认得出被改过的原文），
   因此**任何"改一改骗过判官"的路线都不成立**；要测文风只能换协议（绝对评分+匿名，且已知它测的是密度）。

## 10. 接手须知（五分钟上手）

1. 数据：`results/judge_abs_inputs.json` 是**唯一**标准 24 篇（12 人写 + 12 机器），
   所有指纹数字都在这批上算，不要换样本，否则不可比；
2. 一键复现：`python -X utf8 code/run_all.py`（回归门 → v4 → 重新生成本文 → 42 项校验，全绿才算数）；
3. 回归门：`python -X utf8 code/regress.py --json`，四条管线重算需与存档一致（容差 ±0.002）；
4. 指纹：`python -X utf8 code/style_fingerprint.py`（AUC 已内置）；
5. 判官：`whu-activity` + `deepseek-flash`，调 `subagent(provider="whu-activity", model="deepseek-flash")`；
   **该 key 是活动 key，有有效期**，失效时换 key 或换模型，勿改默认模型；
6. 本文件的数字全部由 `code/ledger_page.py` 生成、`code/ledger_verify.py` 校验；
7. 复现任何一条结论：查上表最后一列的 `results/*.json` 路径，不要重跑实验。

## 一句话总结

> 在这套测量下，「人味」= **结构可伪造（段/句/主语省略，dist 1.94≈人类自距 1.85）、
> 密度与惯性不可伪造（标点 AUC .875、复读 AUC .094）**；
> 而判官在配对模式下认的是原文，不是文风——所以"像不像人"这件事，
> 用配对判官是测不出来的，只能用绝对评分，而绝对评分测的是短句密度。
"""
