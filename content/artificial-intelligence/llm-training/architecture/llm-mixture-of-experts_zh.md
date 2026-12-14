---
title: "I.C.04 混合专家：路由与负载均衡"
unlisted: true
permalink: ai/llm_training/llm_mixture_of_experts_zh
---

[[llm-mixture-of-experts_en|I.C.04 English]] · [[artificial-intelligence/llm-training/architecture/index|I.C.00 模型架构]] · [[llm-training-overview_zh|I.C.01 LLM 训练总览]]

混合专家（mixture of experts，MoE）层用若干个专家子网络加一个路由器（router）取代单个前馈网络，路由器把每个 token 送到其中少数几个专家。本篇介绍路由和共享专家的作用，以及让专家负载保持均衡的两种办法：辅助均衡损失（Switch Transformers）和 DeepSeek-V3 不使用辅助损失的偏置方法。

```mermaid
flowchart LR
    T["token 表示"] --> R["路由器：亲和度分数"]
    R -->|"被选中的专家"| E["路由专家"]
    T --> S["共享专家：处理每个 token"]
    E --> O["合并输出"]
    S --> O
```

## 1. 路由与共享专家

混合专家的路由为每个 token 选择若干专家子网络。共享专家可以处理每一个 token；把它们说成必然是“常识专家”，是赋予了架构本身并不能确立的含义。

## 2. 辅助均衡损失

对于 Switch 式的 top-1 路由，一种均衡损失是

$$
L_{\rm aux}=\alpha N\sum_{i=1}^N f_iP_i,
$$

其中 $f_i$ 是分配给专家 $i$ 的 token 比例，$P_i$ 是它的平均路由概率。这会鼓励均衡使用，但不保证各专家分工相同，也不保证实际负载相等。参见 [Switch Transformers](https://arxiv.org/abs/2101.03961)。

## 3. DeepSeek-V3 的无辅助损失均衡

DeepSeek-V3 不用辅助损失，而是调整每个专家的偏置来均衡负载；这个偏置只用于**选择**专家：负载过高的专家偏置降低，负载过低的专家偏置升高。它并不是一种通用的“在 softmax 之前”的修改：被选中专家的混合权重由未加偏置的亲和度分数决定。技术报告还描述了另一个按序列计算的均衡项。参见 [DeepSeek-V3](https://arxiv.org/html/2412.19437v2)。
