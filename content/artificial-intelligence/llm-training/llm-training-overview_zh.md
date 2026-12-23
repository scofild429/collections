---
title: "I-B-01 LLM 训练总览"
unlisted: true
permalink: ai/llm_training/llm_training_overview_zh
---

[[llm-training-overview_en|I-B-01 English]] · [[artificial-intelligence/llm-training/index|I-B LLM 训练]]

**大语言模型**（large language model，LLM）写文字的方式，是一遍又一遍地猜下一小段文字（下一个 **token**）应该是什么。

这组笔记讲它怎样把文字变成这个猜测，怎样让海量的计算变快，以及之后怎样用打分或人的偏好来改进模型。这一篇跟着一个 token 走完整个模型，比较主训练之后用的各种方法，并建议一个阅读顺序。从奖励中学习（强化学习）的背景知识见 [[artificial-intelligence/reinforcement-learning/index|I-A 强化学习]]。

## 1. 从文本到预测的路径

```mermaid
flowchart LR
    T["文本"] --> K["分词器：ID"]
    K --> E["嵌入表"]
    E --> B["Transformer 块"]
    B --> O["输出投影：下一个 token 的 logits"]
    B -.-> H["额外的头：未来 token（MTP）"]
```

模型是一叠一模一样的层，叫 **Transformer 块**。在每一块里，**注意力**（attention）让文字中的每个位置去看其他位置，挑出有用的信息。然后一个 **前馈网络**（feed-forward network），或者一个混合专家层，再单独处理每个位置。最后，模型给每一个可能的下一个 token 打一个分（**logit**）。

| 步骤 | 发生了什么 | 笔记 |
|---|---|---|
| 分词与嵌入 | 文本变成 ID 编号，每个 ID 再变成一串数字（一个向量） | [[llm-tokenizers-and-embeddings_zh\|I-B-02 LLM 的分词器与词元嵌入]] |
| 加入位置 | 模型通过旋转一部分数字来标记每个 token 的位置（RoPE）。YaRN 把它拉伸，好处理更长的文字 | [[llm-position-encoding-rope-and-yarn_zh\|I-B-03 位置编码：RoPE 与 YaRN]] |
| 注意力 | 注意力按小块来算，从不建出完整的那张表 | [[llm-flashattention-and-online-softmax_zh\|I-B-06 FlashAttention 与在线 softmax]] |
| 前馈 | 在 MoE 模型里，路由器把每个 token 送到少数几个专门的子网络（专家） | [[llm-mixture-of-experts_zh\|I-B-04 混合专家]] |
| 预测 | 给下一个 token 打分，也可以顺便给它后面的几个 token 打分 | [[llm-multi-token-prediction_zh\|I-B-05 多 token 预测]] |
| 矩阵乘法 | GPU 上的专用单元（Tensor Core）做大部分计算，混用低精度和高精度 | [[llm-tensor-cores-and-mixed-precision_zh\|I-B-07 Tensor Core 与混合精度]] |

## 2. 后训练方法比较

主训练（预训练）之后，还可以用分数（**奖励**，reward）或 **偏好**（preference，两个回答哪个更好）进一步调整模型。各种方法的区别在于从什么数据中学习，以及训练时还需要哪些额外的模型。**策略**（policy）就是正在训练的模型；**参考策略**（reference policy）是它的一份冻结的副本，用来防止它偏离太远。

| 方法 | 学习来源 | 训练时需要的额外模型 | 笔记 |
|---|---|---|---|
| PPO | 给模型自己写的回答打的分（来自奖励模型、检查程序或固定规则） | critic（预测分数的模型）、参考策略、打分来源 | [[llm-rl-fine-tuning-with-ppo_zh\|I-B-08 用 PPO 做强化学习微调]] |
| GRPO | 给同一个 prompt 的一组回答打的分 | 参考策略和打分来源；没有 critic | [[llm-grpo_zh\|I-B-09 GRPO]] |
| DPO | 一批现成的回答对，一个被选中，一个被拒绝 | 参考策略；没有单独的奖励模型 | [[llm-dpo_zh\|I-B-10 DPO]] |
| 同策略蒸馏 | 更强的“教师”模型在“学生”模型起头的文字上给出的输出 | 教师模型 | 第 2.1 节 |

### 2.1 同策略蒸馏（待研究的主题）

这是我还想深入研究的主题。思路是：让学生模型先写出一些回答的开头，然后训练它去贴近教师模型在这些地方接下来会写的内容，或者教师给每个 token 的概率。这样教师给出的建议，正好针对学生自己真正会走到的那些情形。

一个完整的方法必须确定几件事：

- 学生的文字怎么采样；
- 两个模型之间的差别从哪个方向来衡量；
- 按 token 还是按整个回答加权；
- 能以什么方式使用教师模型；
- 采样对训练的影响是估算出来，还是直接忽略。

本节并没有描述某个具体的已发表方法，也不是测试过的训练方案。

## 3. 阅读顺序

第 1 节的表格按 token 在模型里经过的路径排列。读笔记时，按编号的顺序读就好。从 [[llm-tokenizers-and-embeddings_zh|I-B-02 LLM 的分词器与词元嵌入]] 到 [[llm-multi-token-prediction_zh|I-B-05 多 token 预测]]，讲的是模型的结构。[[llm-flashattention-and-online-softmax_zh|I-B-06 FlashAttention]] 和 [[llm-tensor-cores-and-mixed-precision_zh|I-B-07 Tensor Core]] 讲的是 GPU 怎样让它运行得更快，这两篇什么时候读都可以。

后训练方法部分先读 [[rl-policy-gradient-and-actor-critic_zh|I-A-04 策略梯度与 Actor-Critic]]，再读 PPO，然后是 GRPO（PPO 的一个变体），最后是 DPO：它把整个从奖励中学习的循环，换成了一个更简单的偏好损失。
