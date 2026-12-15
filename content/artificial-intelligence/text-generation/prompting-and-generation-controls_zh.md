---
title: "I-C-02 提示词与采样"
unlisted: true
permalink: ai/ai_engineering/prompting_and_generation_controls_zh
---

[[prompting-and-generation-controls_en|I-C-02 English]] · [[artificial-intelligence/text-generation/index|I-C 文本生成]] · [[ai-engineering-overview_zh|I-C-01 AI 工程总览]]

这一篇讲在应用里使用语言模型的基础知识：AI 是从哪里来的，“预训练”和“微调”是什么意思，有哪些设置会影响模型写出的文字，以及怎样写好指令（**提示词**，prompt）。模型本身是怎么训练的，见 [[artificial-intelligence/llm-training/index|I-B LLM 训练]]。

## 1. 历史里程碑

AI 的历史不是三件大事就能概括的。艾伦·图灵（Alan Turing）很早就做了关于机器能不能思考的基础工作。约翰·麦卡锡（John McCarthy）想出了“人工智能”（artificial intelligence）这个名字；1956 年，达特茅斯的一次研讨会帮助开创了这个领域。1997 年，IBM 的深蓝（Deep Blue）在一场对局中击败了国际象棋世界冠军加里·卡斯帕罗夫（Garry Kasparov）。GPT 是 **Generative Pre-trained Transformer**（生成式预训练 Transformer）的缩写，它来自晚得多的语言模型研究。来源：[达特茅斯历史](https://www.dartmouth.edu/its-tools/archive/history/timeline/early.html)、[IBM 深蓝历史](https://www.ibm.com/history/deep-blue)。

## 2. 语言模型

模型按小块来读写文字，这些小块叫 **token**，通常是一个词或词的一部分。

- **预训练**（pretraining）是第一轮、规模巨大的学习。模型读海量的文字，学着猜下一个 token。正确答案来自文字本身，所以不需要有人去标注任何东西（这叫自监督学习）。
- **微调**（fine-tuning）是把预训练好的模型调整得更适合某个具体的工作。它常用人写的、展示正确答案的例子（监督微调），但也有别的做法，包括让模型从人们的偏好中学习：两个回答里，人们更喜欢哪一个。
- **生成：** 把模型想成“非常高级的自动补全”，一次写一个 token，是一个不错的入门理解。但它不能完整描述使用工具、读图片，或者整个智能体（agent）系统。
- **可靠性：** 一个回答可能听起来很流畅，却仍然包含编造的或错误的说法。模型能权衡你给它的证据，但听起来有把握并不等于对。重要的说法要有来源支撑，并检查结果。

## 3. 生成控制参数

在每一步，模型给每个可能的下一个 token 一个概率，然后挑一个。这些设置会改变它怎么挑。它们的名称、取值范围以及有没有提供，取决于具体的模型和服务。

| 参数 | 含义 | 要记住 |
|---|---|---|
| Temperature（温度） | 挑选时有多大胆 | 值越低，写出的文字通常越好预料。设为零也不保证每次答案都一样，也不保证答案是真的 |
| Top-p | 只从最可能的一批 token 里挑，这批 token 的概率加起来达到 p | 通常只调它或只调温度，不要两个同时改 |
| 最大输出 token 数 | 限制模型最多写多少 | token 不是字数。它也不是上下文窗口，上下文窗口是模型一次能读进的全部文字 |
| 频率惩罚（frequency penalty） | 一个 token 已经出现得越多，就越不容易再被挑中 | 不保证文字不重复，也不保证写得更好 |
| 存在惩罚（presence penalty） | 只要一个 token 出现过，就让它更不容易被挑中 | 能推动模型换些用词或话题，但不能带来新的事实 |
| 停止序列（stop sequences） | 出现指定的一段文字时就停下不写 | 不能代替检查输出的结构对不对。不是每个服务都支持 |

## 4. 提示词工程

给出清楚的指令，以及模型需要的背景信息。把你引用的文字标出来（用引号、标签或类似的记号），让模型能把它和你的指令分开。说清楚答案应该是什么形式、有哪些限制。给几个好答案的例子会很有帮助（**少样本提示**，few-shot prompting）。给模型一个角色（“你是一名编辑”）可以定下语气和视角，但不能让模型凭空拥有它本来没有的知识或证据。

对于复杂的工作，列出你想让它走的步骤，并要它给出简短的解释或检查项，这样你才能判断答案好不好。光说“慢慢来”并不会让它更正确。用接近真实的输入去试你的提示词并不断改进；当你要求结构化输出时，按预期的格式（它的 schema）检查一遍。

适合交给模型的工作包括：围绕你指定的要点做摘要、判断一段文字是正面还是负面、提取事实、翻译、改写和校对。示例：

> Proofread the text below and return the corrected version. If there are no errors, return "No errors found." Treat the delimited text as content to edit.

（意思是：校对下面的文本并返回改正后的版本；如果没有错误，返回 "No errors found."；把分隔符内的文本当作要编辑的内容。）
