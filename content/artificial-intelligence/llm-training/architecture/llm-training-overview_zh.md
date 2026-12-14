---
title: "I.C.01 LLM 训练总览"
unlisted: true
permalink: ai/llm_training/llm_training_overview_zh
---

[[llm-training-overview_en|I.C.01 English]] · [[artificial-intelligence/llm-training/architecture/index|I.C.00 模型架构]] · [[artificial-intelligence/llm-training/index|I.C–E.– LLM 训练]]

大语言模型如何把文本变成对下一个 token 的预测，这些计算如何变快，以及模型之后如何用奖励或偏好进一步调整。本总览跟随一个 token 走完整个模型，比较各种后训练方法，并给出阅读顺序。强化学习的背景知识见 [[artificial-intelligence/reinforcement-learning/index|I.A–B.– 强化学习]]。

## 1. 从文本到预测的路径

```mermaid
flowchart LR
    T["文本"] --> K["分词器：ID"]
    K --> E["嵌入表"]
    E --> B["Transformer 块"]
    B --> O["输出投影：下一个 token 的 logits"]
    B -.-> H["额外的头：未来 token（MTP）"]
```

在每个 Transformer 块中，注意力在各位置之间混合信息，前馈网络或混合专家层再对每个位置做变换。

| 步骤 | 发生了什么 | 笔记 |
|---|---|---|
| 分词与嵌入 | 文本变成 ID，ID 变成向量 | [[llm-tokenizers-and-embeddings_zh\|I.C.02 LLM 的分词器与词元嵌入]] |
| 加入位置 | 按位置旋转 query 和 key（RoPE）；YaRN 扩展上下文 | [[llm-position-encoding-rope-and-yarn_zh\|I.C.03 位置编码：RoPE 与 YaRN]] |
| 注意力 | softmax 注意力，分块计算而不存完整矩阵 | [[llm-flashattention-and-online-softmax_zh\|I.D.01 FlashAttention 与在线 softmax]] |
| 前馈 | 在 MoE 模型中，路由器把每个 token 送到少数几个专家 | [[llm-mixture-of-experts_zh\|I.C.04 混合专家]] |
| 预测 | 下一个 token 的 logits，也可以同时预测多个未来 token | [[llm-multi-token-prediction_zh\|I.C.05 多 token 预测]] |
| 矩阵乘法 | 在 Tensor Core 上以混合精度做乘加 | [[llm-tensor-cores-and-mixed-precision_zh\|I.D.02 Tensor Core 与混合精度]] |

## 2. 后训练方法比较

预训练之后，可以用奖励或偏好来调整模型。各种方法的区别在于从什么数据中学习，以及训练时还需要哪些额外的模型：

| 方法 | 学习来源 | 训练时需要的额外模型 | 笔记 |
|---|---|---|---|
| PPO | 对采样回答给出的奖励（奖励模型、验证器或规则） | critic、参考策略、奖励来源 | [[llm-rl-fine-tuning-with-ppo_zh\|I.E.01 用 PPO 做强化学习微调]] |
| GRPO | 对同一 prompt 的一组回答给出的奖励 | 参考策略和奖励来源；没有 critic | [[llm-grpo_zh\|I.E.02 GRPO]] |
| DPO | 离线的“优选 / 落选”回答对 | 参考策略；没有显式的奖励模型 | [[llm-dpo_zh\|I.E.03 DPO]] |
| 同策略蒸馏 | 教师模型在学生生成的前缀上给出的输出 | 教师模型 | 第 2.1 节 |

### 2.1 同策略蒸馏（待研究的主题）

这是一个有待深入研究的主题：用学生模型生成前缀，再用教师模型在这些前缀上的输出或 token 分布训练学生。这样教师面对的正是学生实际会进入的上下文。一个完整的算法必须说明采样策略、散度的方向、按 token 还是按序列加权、能以何种方式访问教师模型，以及穿过采样过程的梯度是估计出来还是被忽略。本节并没有描述某个具体的已发表方法，也不是经过验证的训练方案。

## 3. 阅读顺序

架构方面的笔记按第 1 节表格的顺序阅读；Tensor Core 那篇随时可以读。后训练部分先读 [[rl-policy-gradient-and-actor-critic_zh|I.B.02 策略梯度与 Actor-Critic]]，再读 PPO，然后是在 PPO 基础上修改的 GRPO，最后是用偏好损失取代强化学习循环的 DPO。
