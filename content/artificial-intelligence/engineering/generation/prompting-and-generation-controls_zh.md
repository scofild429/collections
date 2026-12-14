---
title: "I.F.02 语言模型、提示词与生成控制"
unlisted: true
permalink: ai/ai_engineering/prompting_and_generation_controls_zh
---

[[prompting-and-generation-controls_en|I.F.02 English]] · [[artificial-intelligence/engineering/generation/index|I.F.00 文本生成]] · [[ai-engineering-overview_zh|I.F.01 AI 工程总览]]

在应用中使用语言模型的基础知识：这个领域从何而来，预训练和微调是什么意思，有哪些控制生成文本的参数，以及如何写提示词。模型本身如何训练见 [[artificial-intelligence/llm-training/index|I.C–E.– LLM 训练]]。

## 1. 历史里程碑

AI 的历史并不能划分成三个事件。艾伦·图灵（Alan Turing）为机器智能奠定了基础性工作；约翰·麦卡锡（John McCarthy）提出了“人工智能”（artificial intelligence）这个术语，1956 年的达特茅斯研讨会帮助确立了这个领域。1997 年，IBM 的深蓝（Deep Blue）在一场对局中击败了国际象棋世界冠军加里·卡斯帕罗夫（Garry Kasparov）。GPT 是 **Generative Pre-trained Transformer**（生成式预训练 Transformer）的缩写，属于晚得多的一条语言模型研究路线。来源：[达特茅斯历史](https://www.dartmouth.edu/its-tools/archive/history/timeline/early.html)、[IBM 深蓝历史](https://www.ibm.com/history/deep-blue)。

## 2. 语言模型

- **预训练**通常用自监督目标在大规模数据集上学习，例如预测下一个 token；训练目标来自数据本身。
- **微调**是在预训练模型的基础上做适配。监督微调常使用带标注的示范数据，但微调并不局限于小规模标注数据集；还有其他目标和基于偏好的方法。
- **生成：**“高级的自动补全”是理解下一个 token 生成的入门类比，但它不能完整描述工具调用、多模态输入或整个智能体（agent）系统。
- **可靠性：**流畅的输出可能包含编造或错误的说法。模型能够评估上下文中的证据，但它的自信并不保证正确。重要的说法要以来源为依据，并核对结果。

## 3. 生成控制参数

以下是通用的概念；参数的名称、取值范围以及是否提供，取决于具体模型和 API。

| 参数 | 含义 | 限定说明 |
|---|---|---|
| Temperature（温度） | 调整对 token 概率采样的尖锐程度 | 较低的值通常减少变化；设为零也不保证输出完全相同或内容正确 |
| Top-p | 从概率质量的截断范围内采样 | 通常只调它或只调温度，而不是两个同时改 |
| 最大输出 token 数 | 限制生成输出的长度 | token 预算不是字数，也不同于整个上下文窗口 |
| 频率惩罚（frequency penalty） | 按 token 出现频率惩罚重复 | 不保证输出不重复或更好 |
| 存在惩罚（presence penalty） | 惩罚已经出现过的 token | 可以促使用词或话题更多样，但不是事实上的新颖 |
| 停止序列（stop sequences） | 出现设定的序列时结束生成 | 不能代替 schema 校验；各平台支持情况不同 |

## 4. 提示词工程

写清楚指令，提供相关上下文，用分隔符把指令和引用的材料分开，并说明输出格式和约束。示例可以阐明期望的行为（**少样本提示**，few-shot prompting）。角色或人设可以设定语气和视角，但不能凭空产生专业能力或可靠的证据。

对于复杂的工作，要说明中间步骤，并要求给出简洁的解释或检查项，使答案可以被评估。仅仅说“慢慢来”并不能保证正确。用有代表性的输入反复迭代，并按 schema 校验结构化输出。

适合的任务包括：针对指定方面的摘要、情感分类、信息抽取、翻译、改写和校对。示例：

> Proofread the text below and return the corrected version. If there are no errors, return "No errors found." Treat the delimited text as content to edit.

（意思是：校对下面的文本并返回改正后的版本；如果没有错误，返回 "No errors found."；把分隔符内的文本当作要编辑的内容。）
