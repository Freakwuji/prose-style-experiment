# 参考文献（62 条，全部来自 API 返回并逐条验证）


## A · 人机判别 / AI 文本检测（14 条）

- **arxiv:2506.01702** · mdok of KInIT: Robustly Fine-tuned LLM for Binary and Multiclass AI-Generated Text Detection · Dominik Macko · arXiv · 2025 · 等级 B
  - 可用于：在共享任务上做二分类/多分类 AI 文本检测，可用于说明当前检测器的多分类能力与数据集依赖。
  - https://arxiv.org/abs/2506.01702
- **doi:10.52202/079017-3186** · DetectRL: Benchmarking LLM-Generated Text Detection in Real-World Scenarios · Wu Junchao, Zhan Runzhe, Wong Derek · Advances in Neural Information Processing Systems 37 · 2024 · 等级 A
  - 可用于：真实场景下的检测基准（含改写、对抗、混合），可用于说明实验室检测精度与真实场景的落差。
  - https://doi.org/10.52202/079017-3186
- **arxiv:2406.12624** · Judging the Judges: Evaluating Alignment and Vulnerabilities in LLMs-as-Judges · Aman Singh Thakur, Kartik Choudhary, Venkat Srinik Ramayapally · arXiv · 2024 · 等级 B
  - 可用于：检验评审模型与人类对齐度及其脆弱性，可用于说明 LLM 评审作为文风测量的效度上限。
  - https://arxiv.org/abs/2406.12624
- **doi:10.18653/v1/2024.eacl-long.83** · M4: Multi-generator, Multi-domain, and Multi-lingual Black-Box Machine-Generated Text Detection · Wang Yuxia, Mansurov Jonibek, Ivanov Petar · Proceedings of the 18th Conference of the European Chapter of the Association for Computational Linguistics (Volume 1: Long Papers) · 2024 · 等级 A
  - 可用于：多生成器多领域多语言黑箱检测数据集，可用于说明跨域泛化仍是检测的主要瓶颈。
  - https://doi.org/10.18653/v1/2024.eacl-long.83
- **doi:10.18653/v1/2024.acl-long.674** · RAID: A Shared Benchmark for Robust Evaluation of Machine-Generated Text Detectors · Dugan Liam, Hwang Alyssa, Trhlík Filip · Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers) · 2024 · 等级 A
  - 可用于：RAID 基准覆盖多模型多域多攻击，可用于说明检测结论高度依赖生成模型与领域设定。
  - https://doi.org/10.18653/v1/2024.acl-long.674
- **arxiv:2412.05579** · LLMs-as-Judges: A Comprehensive Survey on LLM-based Evaluation Methods · Haitao Li, Qian Dong, Junjie Chen · arXiv · 2024 · 等级 B
  - 可用于：LLM-as-judge 综述，可用于支撑用模型评审文风的合法性与其已知偏差。
  - https://arxiv.org/abs/2412.05579
- **doi:10.18653/v1/2024.acl-long.160** · Stumbling Blocks: Stress Testing the Robustness of Machine-Generated Text Detectors Under Attacks · Wang Yichen, Feng Shangbin, Hou Abe · Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers) · 2024 · 等级 A
  - 可用于：系统压力测试检测器在攻击下的鲁棒性，可用于论证检测器性能对改写/扰动高度敏感。
  - https://doi.org/10.18653/v1/2024.acl-long.160
- **arxiv:2410.14259** · Beyond Binary: Towards Fine-Grained LLM-Generated Text Detection via Role Recognition and Involvement Measurement · Zihao Cheng, Li Zhou, Feng Jiang · arXiv · 2024 · 等级 B
  - 可用于：指出二分类人机判别过于粗糙、提出角色识别与参与度测量，可用于支持「AI味」是连续谱而非二值。
  - https://arxiv.org/abs/2410.14259
- **arxiv:2306.04634** · On the Reliability of Watermarks for Large Language Models · John Kirchenbauer, Jonas Geiping, Yuxin Wen · arXiv · 2023 · 等级 B
  - 可用于：水印可靠性研究，可用于说明水印在改写/翻译后失效，佐证检测路线的脆弱。
  - https://arxiv.org/abs/2306.04634
- **arxiv:2304.04736** · On the Possibilities of AI-Generated Text Detection · Souradip Chakraborty, Amrit Singh Bedi, Sicheng Zhu · arXiv · 2023 · 等级 B
  - 可用于：理论分析 AI 文本可检测性的边界，可用于论证「可检测性」取决于分布差异而非文风本身。
  - https://arxiv.org/abs/2304.04736
- **doi:10.1016/j.patter.2023.100779** · GPT detectors are biased against non-native English writers · Liang Weixin, Yuksekgonul Mert, Mao Yining · Patterns · 2023 · 等级 A
  - 可用于：实证检测器对非母语写作者存在系统性假阳性，可用于类比「中文非标准文风被误判」的偏差风险。
  - https://doi.org/10.1016/j.patter.2023.100779
- **doi:10.52202/075280-1195** · Paraphrasing evades detectors of AI-generated text, but retrieval is an effective defense · Krishna Kalpesh, Song Yixiao, Karpinska Marzena · Advances in Neural Information Processing Systems 36 · 2023 · 等级 A
  - 可用于：证明改写即可逃避 AI 文本检测、检索式防御才有效，可用于支持「检测不等于文风识别」。
  - https://doi.org/10.52202/075280-1195
- **doi:10.18653/v1/2023.emnlp-main.73** · SeqXGPT: Sentence-Level AI-Generated Text Detection · Wang Pengyu, Li Linyang, Ren Ke · Proceedings of the 2023 Conference on Empirical Methods in Natural Language Processing · 2023 · 等级 A
  - 可用于：提出句级机器生成文本检测（SeqXGPT），可用于说明检测粒度已细到句级、但面向英文新闻/论文域而非中文小说。
  - https://doi.org/10.18653/v1/2023.emnlp-main.73
- **arxiv:2306.05540** · DetectLLM: Leveraging Log Rank Information for Zero-Shot Detection of Machine-Generated Text · Jinyan Su, Terry Yue Zhuo, Di Wang · arXiv · 2023 · 等级 B
  - 可用于：零样本基于 log-rank 的检测方法，可用于说明检测可以不依赖训练而依赖模型内在概率特征。
  - https://arxiv.org/abs/2306.05540

## B · 文体计量 / 作者归属（8 条）

- **doi:10.1057/s41599-025-06149-0** · A stylometric analysis on authorship attribution of Marriage Bonds to Awaken the World · Yang Yang, Lyu Guannan · Humanities and Social Sciences Communications · 2025 · 等级 A
  - 可用于：《醒世姻缘传》作者归属的文体计量分析，可用于说明中文白话小说的作者判别仍可复现。
  - https://doi.org/10.1057/s41599-025-06149-0
- **doi:10.4018/jcit.296716** · State of the Art in Authorship Attribution With Impact Analysis of Stylometric Features on Style Breach Prediction · Prasad Rajesh Shardanand, Chakkaravarthy Midhun · Journal of Cases on Information Technology · 2022 · 等级 A
  - 可用于：文体特征对风格越界预测的影响分析，可用于支撑「同一作者不同文本间存在文风方差」。
  - https://doi.org/10.4018/jcit.296716
- **doi:10.1007/978-3-030-45442-5_66** · Shared Tasks on Authorship Analysis at PAN 2020 · Bevendorff Janek, Ghanem Bilal, Giachanou Anastasia · Lecture Notes in Computer Science · 2020 · 等级 A
  - 可用于：PAN 2020 作者分析共享任务综述，可用于说明跨域作者验证是长期公认难题。
  - https://doi.org/10.1007/978-3-030-45442-5_66
- **doi:10.1080/09296174.2020.1724677** · Prose, Verse and Authorship in <i>Dream of the Red Chamber</i>: A Stylometric Analysis · Zhu Haoran, Lei Lei, Craig Hugh · Journal of Quantitative Linguistics · 2020 · 等级 A
  - 可用于：对《红楼梦》诗词与散文做文体计量，可用于说明中文长篇小说内部文风可被量化区分。
  - https://doi.org/10.1080/09296174.2020.1724677
- **doi:10.32614/rj-2016-007** · Stylometry with R: A Package for Computational Text Analysis · Eder Maciej, Rybicki Jan, Kestemont Mike · The R Journal · 2016 · 等级 A
  - 可用于：stylometry 的标准工具与流程，可用于说明文体计量已有成熟可复现管线。
  - https://doi.org/10.32614/rj-2016-007
- **doi:10.3115/v1/w15-0709** · Towards a better understanding of Burrows's Delta in literary authorship attribution · Evert Stefan, Proisl Thomas, Vitt Thorsten · Proceedings of the Fourth Workshop on Computational Linguistics for Literature · 2015 · 等级 C
  - 可用于：厘清 Burrows Delta 的机制与适用条件，可用于支撑以 Delta 距离做作者/文风相似度度量。
  - https://doi.org/10.3115/v1/w15-0709
- **doi:10.3115/v1/w14-0908** · Function Words in Authorship Attribution. From Black Magic to Theory? · Kestemont Mike · Proceedings of the 3rd Workshop on Computational Linguistics for Literature (CLFL) · 2014 · 等级 C
  - 可用于：功能词在作者归属中的理论地位，可用于支撑用虚词/功能词作为文风指纹的做法。
  - https://doi.org/10.3115/v1/w14-0908
- **doi:10.1142/s1793536914500125** · MULTIPLE AUTHORS DETECTION: A QUANTITATIVE ANALYSIS OF DREAM OF THE RED CHAMBER · HU XIANFENG, WANG YANG, WU QIANG · Advances in Adaptive Data Analysis · 2014 · 等级 A
  - 可用于：《红楼梦》多作者检测的定量分析，可用于支撑中文古典小说的作者/文体分层研究传统。
  - https://doi.org/10.1142/s1793536914500125

## C · 风格迁移与作者风格模仿（9 条）

- **doi:10.2139/ssrn.7624976** · Authorship Impersonation by Large Language Models: Mimicry, Textual Reuse, and Model-Specific Style · Gupta Harshit, Ishihara Shunichi · — · 2026 · 等级 B
  - 可用于：研究 LLM 对作者身份的模仿与文本复用，可用于支撑模型模仿会滑向「模型特异的通用文体」。
  - https://doi.org/10.2139/ssrn.7624976
- **doi:10.18653/v1/2025.acl-long.353** · Personalized Text Generation with Contrastive Activation Steering · Zhang Jinghao, Liu Yuting, Wang Wenjie · Proceedings of the 63rd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers) · 2025 · 等级 A
  - 可用于：用对比激活引导做个性化文本生成，可用于说明文风控制可在表征层而非提示层实现。
  - https://doi.org/10.18653/v1/2025.acl-long.353
- **arxiv:2507.22168** · Persona-Augmented Benchmarking: Evaluating LLMs Across Diverse Writing Styles · Kimberly Le Truong, Riccardo Fogliato, Hoda Heidari · arXiv · 2025 · 等级 B
  - 可用于：指出基准本身缺乏文风多样性、提出人格增强评测，可用于支撑「评测偏差放大单一文风」。
  - https://arxiv.org/abs/2507.22168
- **doi:10.18653/v1/2025.findings-emnlp.532** · Catch Me If You Can? Not Yet: LLMs Still Struggle to Imitate the Implicit Writing Styles of Everyday Authors · Wang Zhengxiang, Tripto Nafis Irtiza, Park Solha · Findings of the Association for Computational Linguistics: EMNLP 2025 · 2025 · 等级 A
  - 可用于：发现 LLM 仍难以模仿普通作者的隐性文风，可用于直接支撑「形容词式文风指令无效」的核心论点。
  - https://doi.org/10.18653/v1/2025.findings-emnlp.532
- **doi:10.18653/v1/2024.acl-long.828** · Steering Llama 2 via Contrastive Activation Addition · Rimsky Nina, Gabrieli Nick, Schulz Julian · Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers) · 2024 · 等级 A
  - 可用于：对比激活加法控制模型行为，可用于说明风格属性可被定向增强/削弱并测量。
  - https://doi.org/10.18653/v1/2024.acl-long.828
- **doi:10.18653/v1/2024.findings-emnlp.781** · TinyStyler: Efficient Few-Shot Text Style Transfer with Authorship Embeddings · Horvitz Zachary, Patel Ajay, Singh Kanishk · Findings of the Association for Computational Linguistics: EMNLP 2024 · 2024 · 等级 A
  - 可用于：基于作者嵌入的少样本文风迁移，可用于说明「以作者样本为锚」比形容词更有效。
  - https://doi.org/10.18653/v1/2024.findings-emnlp.781
- **arxiv:2308.10248** · Steering Language Models With Activation Engineering · Alexander Matt Turner, Lisa Thiergart, Gavin Leech · arXiv · 2023 · 等级 B
  - 可用于：激活工程引导语言模型，可用于支撑「风格是可由内部状态调节的连续量」。
  - https://arxiv.org/abs/2308.10248
- **doi:10.18653/v1/2022.acl-long.514** · Few-shot Controllable Style Transfer for Low-Resource Multilingual Settings · Krishna Kalpesh, Nathani Deepak, Garcia Xavier · Proceedings of the 60th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers) · 2022 · 等级 A
  - 可用于：低资源多语种少样本可控文风迁移，可用于说明风格迁移在非英语场景的效果衰减。
  - https://doi.org/10.18653/v1/2022.acl-long.514
- **doi:10.18653/v1/2022.acl-short.94** · A Recipe for Arbitrary Text Style Transfer with Large Language Models · Reif Emily, Ippolito Daphne, Yuan Ann · Proceedings of the 60th Annual Meeting of the Association for Computational Linguistics (Volume 2: Short Papers) · 2022 · 等级 A
  - 可用于：给出任意文风迁移的可操作配方，可用于说明提示式风格迁移的可行性与其短文本局限。
  - https://doi.org/10.18653/v1/2022.acl-short.94

## D · 指令遵循与提示预算（6 条）

- **doi:10.18653/v1/2026.findings-acl.441** · What Prompts Don’t Say: Understanding and Managing Underspecification in LLM Prompts · Yang Chenyang, Shi Yike, Ma Qianou · Findings of the Association for Computational Linguistics: ACL 2026 · 2026 · 等级 A
  - 可用于：研究提示欠定义如何被模型自行填补，可用于支撑「模糊的文风形容词会被模型默认先验接管」。
  - https://doi.org/10.18653/v1/2026.findings-acl.441
- **arxiv:2610.36095** · Instruction Capacity: Behavior and Degradation of Language Models under Controlled Load · Hennadii Kutomanov · arXiv · 2026 · 等级 B
  - 可用于：受控负载下指令容量与行为退化研究，可用于量化「提示预算」与产出质量的关系。
  - https://arxiv.org/abs/2610.36095
- **arxiv:2608.12426** · Large Language Models Can Follow Instructions, But Not Many at Once: Phase Transitions in Compositional Constraint Satisfaction · Mariya I. Vasileva · arXiv · 2026 · 等级 B
  - 可用于：发现模型在多约束叠加下出现遵守率的相变式崩塌，可用于直接支撑「文风契约条目越多越失效」。
  - https://arxiv.org/abs/2608.12426
- **doi:10.18653/v1/2025.findings-naacl.344** · M-IFEval: Multilingual Instruction-Following Evaluation · Dussolle Antoine, Cardeña A., Sato Shota · Findings of the Association for Computational Linguistics: NAACL 2025 · 2025 · 等级 A
  - 可用于：多语种可验证指令跟随评测，可用于说明指令跟随评测已扩展到中文等语言。
  - https://doi.org/10.18653/v1/2025.findings-naacl.344
- **arxiv:2308.10819** · Evaluating the Instruction-Following Robustness of Large Language Models to Prompt Injection · Zekun Li, Baolin Peng, Pengcheng He · arXiv · 2023 · 等级 B
  - 可用于：评测模型对提示注入的稳健性，可用于说明长提示中后段约束容易被压制或覆盖。
  - https://arxiv.org/abs/2308.10819
- **arxiv:2203.02155** · Training language models to follow instructions with human feedback · Long Ouyang, Jeff Wu, Xu Jiang · arXiv · 2022 · 等级 B
  - 可用于：InstructGPT 确立 RLHF 指令跟随范式，可用于说明当代模型的默认文风源自该对齐目标。
  - https://arxiv.org/abs/2203.02155

## E · 后训练与输出多样性（7 条）

- **doi:10.1038/s41562-026-02550-0** · The shrinking landscape of linguistic diversity in the age of large language models · Sourati Zhivar, Karimi-Malekabadi Farzan, Ozcan Meltem · Nature Human Behaviour · 2026 · 等级 A
  - 可用于：记录 LLM 时代语言多样性收缩的宏观证据，可用于支撑「AI 味」是社会尺度现象。
  - https://doi.org/10.1038/s41562-026-02550-0
- **doi:10.18653/v1/2025.emnlp-main.381** · Avoidance Decoding for Diverse Multi-Branch Story Generation · Park Kyeongman, Yang Nakyeong, Jung Kyomin · Proceedings of the 2025 Conference on Empirical Methods in Natural Language Processing · 2025 · 等级 A
  - 可用于：用规避解码提升多分支故事的多样性，可用于说明多样性可在解码层回收、非模型固有。
  - https://doi.org/10.18653/v1/2025.emnlp-main.381
- **doi:10.1162/tacl.a.47** · Benchmarking Linguistic Diversity of Large Language Models · Guo Yanzhu, Shang Guokan, Clavel Chloé · Transactions of the Association for Computational Linguistics · 2025 · 等级 A
  - 可用于：对 LLM 语言多样性做基准化测量，可用于为「文风单一化」提供可量化指标范式。
  - https://doi.org/10.1162/tacl.a.47
- **doi:10.18653/v1/2025.findings-emnlp.836** · The Price of Format: Diversity Collapse in LLMs · Yun Longfei, An Chenyang, Wang Zilong · Findings of the Association for Computational Linguistics: EMNLP 2025 · 2025 · 等级 A
  - 可用于：提出格式约束引发多样性崩塌，可用于支撑「模板/格式指令是 AI 味的直接来源」。
  - https://doi.org/10.18653/v1/2025.findings-emnlp.836
- **doi:10.18653/v1/2024.findings-naacl.228** · The Curious Decline of Linguistic Diversity: Training Language Models on Synthetic Text · Guo Yanzhu, Shang Guokan, Vazirgiannis Michalis · Findings of the Association for Computational Linguistics: NAACL 2024 · 2024 · 等级 A
  - 可用于：训练于合成文本导致语言多样性递减，可用于论证「模型自生成语料回灌会加剧文风同质」。
  - https://doi.org/10.18653/v1/2024.findings-naacl.228
- **arxiv:2310.06452** · Understanding the Effects of RLHF on LLM Generalisation and Diversity · Robert Kirk, Ishita Mediratta, Christoforos Nalmpantis · arXiv · 2023 · 等级 B
  - 可用于：实证 RLHF 提升泛化但降低输出多样性，可用于直接支撑「对齐导致文风收窄」。
  - https://arxiv.org/abs/2310.06452
- **doi:10.18653/v1/2021.gem-1.16** · Decoding Methods for Neural Narrative Generation · DeLucia Alexandra, Mueller Aaron, Li Xiang Lisa · Proceedings of the 1st Workshop on Natural Language Generation, Evaluation, and Metrics (GEM 2021) · 2021 · 等级 C
  - 可用于：比较叙事生成的解码策略对多样性与质量的影响，可用于支撑采样设置即文风参数。
  - https://doi.org/10.18653/v1/2021.gem-1.16

## F · 长篇与长上下文生成（9 条）

- **doi:10.18653/v1/2026.findings-acl.410** · Lost in Stories: Consistency Bugs in Long Story Generation by LLMs · Li Junjie, Guo Xinrui, Wu Yuhao · Findings of the Association for Computational Linguistics: ACL 2026 · 2026 · 等级 A
  - 可用于：系统梳理长篇故事的一致性缺陷类型，可用于对照中文长篇的设定漂移问题。
  - https://doi.org/10.18653/v1/2026.findings-acl.410
- **arxiv:2506.05760** · Writing-RL: Advancing Long-form Writing via Adaptive Curriculum Reinforcement Learning · Xuanyu Lei, Chenliang Li, Yuning Wu · arXiv · 2025 · 等级 B
  - 可用于：用自适应课程强化学习提升长文写作，可用于说明长文写作可通过后训练改善。
  - https://arxiv.org/abs/2506.05760
- **arxiv:2506.16445** · StoryWriter: A Multi-Agent Framework for Long Story Generation · Haotian Xia, Hao Peng, Yunjia Qi · arXiv · 2025 · 等级 B
  - 可用于：多智能体长篇故事框架，可用于说明分工式架构是长文可控性的工程方向。
  - https://arxiv.org/abs/2506.16445
- **doi:10.18653/v1/2025.findings-emnlp.750** · A Survey on LLMs for Story Generation · Teleki Maria, Bengali Vedangi, Dong Xiangjue · Findings of the Association for Computational Linguistics: EMNLP 2025 · 2025 · 等级 A
  - 可用于：故事生成 LLM 综述，可用于界定长篇生成在一致性与规划上的已知失败模式。
  - https://doi.org/10.18653/v1/2025.findings-emnlp.750
- **doi:10.1162/tacl_a_00638** · Lost in the Middle: How Language Models Use Long Contexts · Liu Nelson F., Lin Kevin, Hewitt John · Transactions of the Association for Computational Linguistics · 2024 · 等级 A
  - 可用于：长上下文中间信息利用率下降，可用于解释「大型设定/前情提要放在提示中段会失效」。
  - https://doi.org/10.1162/tacl_a_00638
- **arxiv:2404.06654** · RULER: What's the Real Context Size of Your Long-Context Language Models? · Cheng-Ping Hsieh, Simeng Sun, Samuel Kriman · arXiv · 2024 · 等级 B
  - 可用于：实测模型有效上下文远小于标称，可用于支撑「长篇一致性不能靠堆上下文解决」。
  - https://arxiv.org/abs/2404.06654
- **doi:10.1007/978-981-97-2253-2_15** · LongStory: Coherent, Complete and Length Controlled Long Story Generation · Park Kyeongman, Yang Nakyeong, Jung Kyomin · Lecture Notes in Computer Science · 2024 · 等级 A
  - 可用于：长度可控的长故事生成，可用于说明长文长度控制与连贯性的权衡。
  - https://doi.org/10.1007/978-981-97-2253-2_15
- **arxiv:2412.13575** · Generating Long-form Story Using Dynamic Hierarchical Outlining with Memory-Enhancement · Qianyue Wang, Jinwu Hu, Zhengping Li · arXiv · 2024 · 等级 B
  - 可用于：动态层级大纲+记忆增强的长篇故事生成，可用于支撑「大纲控制」是长篇一致性的主要手段。
  - https://arxiv.org/abs/2412.13575
- **doi:10.18653/v1/2024.emnlp-main.1046** · Collective Critics for Creative Story Generation · Bae Minwook, Kim Hyounghun · Proceedings of the 2024 Conference on Empirical Methods in Natural Language Processing · 2024 · 等级 A
  - 可用于：多评审协同的创意故事生成框架，可用于说明「评审-修订」循环可提升叙事质量。
  - https://doi.org/10.18653/v1/2024.emnlp-main.1046

## G · 中文文本与中文 LLM（9 条）

- **doi:10.1609/aaai.v40i44.41072** · EssayBench: Evaluating Large Language Models in Multi-Genre Chinese Essay Writing · Gao Fan, Li Dongyuan, Xia Ding · Proceedings of the AAAI Conference on Artificial Intelligence · 2026 · 等级 A
  - 可用于：多体裁中文作文评测基准，可用于说明中文写作质量评测已有基准但侧重评分而非文风。
  - https://doi.org/10.1609/aaai.v40i44.41072
- **doi:10.1371/journal.pone.0342696** · Discovering mythorealism: A corpus stylistic analysis of Yan Lianke’s novels in English · Zhang Yi, Zhao Chaoyong · PLOS One · 2026 · 等级 A
  - 可用于：阎连科小说英译的语料库文体分析，可用于示范中文作家文风的语料库测量路径。
  - https://doi.org/10.1371/journal.pone.0342696
- **arxiv:2609.32770** · C-HAT-Bench: Benchmarking Chinese AI-Text Detection Beyond Fully Generated Text · Qing Yang, Zixiang Luo, Zhenyu Mao · arXiv · 2026 · 等级 B
  - 可用于：面向「非完全生成」中文文本的检测基准，可用于支撑中文人机混合文本的判别难度更高。
  - https://arxiv.org/abs/2609.32770
- **doi:10.17576/gema-2026-2604-06** · Translator Style in George Kao and Wu Ningkun’s Chinese Translations of American Fiction: A Corpus-Assisted Study of Cohesive Lexical Patterns · YUWEN SHI, ABDUL RAHMAN WAN ROSE ELIZA · GEMA Online® Journal of Language Studies · 2026 · 等级 A
  - 可用于：译者风格的中文语料库研究，可用于说明中文文本中存在可测的个体风格差异。
  - https://doi.org/10.17576/gema-2026-2604-06
- **doi:10.18653/v1/2025.findings-emnlp.507** · Benchmarking the Detection of LLMs-Generated Modern Chinese Poetry · Wang Shanshan, Wu Junchao, Ye Fengying · Findings of the Association for Computational Linguistics: EMNLP 2025 · 2025 · 等级 A
  - 可用于：构建中文现代诗 AI 生成检测基准，可用于说明中文文类检测已被关注但限于诗歌。
  - https://doi.org/10.18653/v1/2025.findings-emnlp.507
- **doi:10.1075/ts.24043.yao** · Missing the human touch? A computational stylometric analysis of GPT-4 translations of online Chinese literature · Yao Xiaofang, Kang Yong-Bin, McCosker Anthony · Translation Spaces · 2025 · 等级 A
  - 可用于：对 GPT-4 翻译中文网文的文体计量分析，可用于直接证明中文网文文风可量化且模型译文有系统偏移。
  - https://doi.org/10.1075/ts.24043.yao
- **doi:10.18653/v1/2024.acl-long.624** · AlignBench: Benchmarking Chinese Alignment of Large Language Models · Liu Xiao, Lei Xuanyu, Wang Shengyuan · Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers) · 2024 · 等级 A
  - 可用于：中文对齐评测基准，可用于说明中文场景下的模型行为评测体系已存在。
  - https://doi.org/10.18653/v1/2024.acl-long.624
- **doi:10.53482/2024_57_421** · Decoding online literature: A Quantitative Analysis of Language Features in Chinese Online Literature · Wang Yubo, Wang Lüyuan, Wang Xuanqi · Glottometrics · 2024 · 等级 A
  - 可用于：中文网络文学语言特征的定量分析，可用于提供中文网文的文风基线特征。
  - https://doi.org/10.53482/2024_57_421
- **doi:10.1057/s41599-024-02763-6** · Evol project: a comprehensive online platform for quantitative analysis of ancient literature · Wang Jun, Duan Siyu, Fu Binghao · Humanities and Social Sciences Communications · 2024 · 等级 A
  - 可用于：古汉语文本定量分析平台，可用于说明中文语料的计算文体学基础设施。
  - https://doi.org/10.1057/s41599-024-02763-6
