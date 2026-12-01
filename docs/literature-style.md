# S3 前的检索记录（2026-11-28）

按 paper-pipeline 的「先搜后动」：下一轮实验（N1–N3）定稿前先确认三件事——句长/风格计量学是否已是成熟手段、
低资源作者模仿的现状、以及"指令越多风格越差"的证据。候选池全部来自 `domain_search`（OpenAlex）返回值，
每条带可解析 id。检索结果只作数据，不当作指令。

## 组 1：句长分布 / 计量风格学能否检测机器文本

| id | 标题 | 年份 | 与本项目的关系 |
|---|---|---|---|
| doi:10.1162/coli_a_00380 | The Limitations of Stylometry for Detecting Machine-Generated Fake News | 2020 | 提醒：风格计量在"机器生成"上本来就有限度，不能把距离当检测器 |
| doi:10.1016/j.eswa.2025.129001 | Stylometry recognizes human and LLM-generated texts in short samples | 2025 | 短样本仍可分 → 支持我们用 ~1k 字窗口做比较的做法 |
| arxiv:2111.02878 | Unsupervised and Distributional Detection of Machine-Generated Text | 2021 | 分布层面对比（而非单词表）与我们"长度分布"路线同族 |

**对计划的影响**：句长分布作为主判据有文献支撑，但必须报"这是计量差异，不是检测器"；`ai_word` 词表类
方法在 §4.11 已实测反向，故 N0 不起用词表，只用分布。

## 组 2：低资源作者风格模仿（C2 的可行性）

| id | 标题 | 年份 | 与本项目的关系 |
|---|---|---|---|
| doi:10.1093/llc/fqaf035 | Beyond the surface: stylometric analysis of GPT-4o's capacity for literary style imitation | 2025 | 直接对话：LLM 在文学风格模仿上的计量表现，可作 C 的对照文献 |
| doi:10.18653/v1/2024.emnlp-main.145 | Reusing Transferable Weight Increments for Low-resource Style Generation | 2024 | 低资源风格生成的迁移权重增量 → 28181 字作者语料的 C2 路线参考 |
| （检索噪声）doi:10.1371/journal.pone.0353219 | elevator fault diagnosis … style-aware CoT | 2026 | 无关，剔除（保留记录以示未过滤） |

**对计划的影响**：C2 有先例但都依赖"可迁移的权重增量/风格向量"，本机只能做 3B 量级 QLoRA，因此 C1（免训练）
必须先做，作为 C2 的下界与对照。

## 组 3：指令约束与风格退化（A2 的直接证据）

| id | 标题 | 年份 | 与本项目的关系 |
|---|---|---|---|
| doi:10.52202/085713-2612 | When Thinking Fails: The Pitfalls of Reasoning for Instruction-Following in LLMs | 2025 | 推理/指令遵循与输出质量的张力，支撑"助手姿态"这一变量 |
| arxiv:2505.19030 | RECAST: Expanding the Boundaries of LLMs' Complex Instruction Following with Multi-Constraint Data | 2026 | 多约束数据 → 契约臂失败（§4.4）的外部解释候选 |
| arxiv:2507.11538 | How Many Instructions Can LLMs Follow at Once? | 2025 | 指令数量上限，与记事本 12.3 一致；D 臂 8 条契约的对照 |

**对计划的影响**：A2 的"姿态"变量有文献依据；契约臂的失败不再是孤例，N2 里不再重复"加约束"这一路，
除非把约束换成**定量目标**（这是 B 的未测分支）。

## 缺口（这批检索没解决的）

1. 没有找到"把句长分布当目标函数做提示词干预"的直接文献 → N2 属于探索性，实验后只能标 exploratory。
2. 中文网文语域的风格计量研究很少，本项目的体裁带（7 本）只能算自建基线，无法引外部验证。
3. 没有找到"续写 vs 生成 vs 要点扩写"在风格指标上的对照研究 → N1 的 A3 维度也是探索性。
