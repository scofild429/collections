---
title: "I-B-04 混合专家"
unlisted: true
permalink: ai/llm_training/llm_mixture_of_experts_zh
---

[[llm-mixture-of-experts_en|I-B-04 English]] · [[artificial-intelligence/llm-training/index|I-B LLM 训练]] · [[llm-training-overview_zh|I-B-01 LLM 训练总览]]

普通的 Transformer 块让每个 token 都经过同一个前馈网络。**混合专家**（mixture of experts，MoE）层把这一个网络换成很多个更小的网络，叫 **专家**（expert），再加一个 **路由器**（router），把每个 token 只送到其中几个专家那里。这就像医院的分诊台，把每个病人分到合适的专科医生那里。这样模型就能装下多得多的知识，而每个 token 的计算量并不增加。这一篇讲路由和共享专家的作用，以及两种防止少数专家包揽所有工作的办法：额外加一个均衡惩罚（Switch Transformers），以及 DeepSeek-V3 用的不加惩罚的调整方法。

```mermaid
flowchart LR
    T["token 表示"] --> R["路由器：亲和度分数"]
    R -->|"被选中的专家"| E["路由专家"]
    T --> S["共享专家：处理每个 token"]
    E --> O["合并输出"]
    S --> O
```

## 1. 路由与共享专家

路由器给每个专家打一个分，表示它和当前 token 有多匹配（它的 **亲和度**，affinity），然后挑出分数最高的几个专家。有些设计还有 **共享专家**（shared expert），每个 token 都会经过它们。人们有时把它们叫做“常识专家”，但设计本身并不能保证它们学到的就是这类东西。

## 2. 辅助均衡损失

如果路由器总是选那几个专家，其他专家就闲着，什么也学不到。一个办法是给训练的 **损失**（loss，训练想要尽量减小的那个数）加一项，负载越不均匀，这一项就越大。对于 Switch 式的路由（每个 token 只去一个专家，top-1），均衡损失是

$$
L_{\rm aux}=\alpha N\sum_{i=1}^N f_iP_i,
$$

其中 $f_i$ 是送到专家 $i$ 的 token 所占的比例，$P_i$ 是路由器给它的平均概率。这会推动路由器均匀地使用所有专家，但不保证各专家以同样的方式分工，也不保证负载最后完全相等。参见 [Switch Transformers](https://arxiv.org/abs/2101.03961)。

## 3. DeepSeek-V3 的无辅助损失均衡

DeepSeek-V3 不用那个额外的损失来均衡负载。它给每个专家一个小小的调整值（**偏置**，bias），只在 **挑选** 专家时加到它的分数上。太忙的专家偏置调低，闲着的调高。这并不只是在 softmax 之前给每个分数改一下：专家选定之后，决定每个专家的输出占多大分量的，是它们原来没有调整过的分数。技术报告还描述了另一个按每条序列计算的均衡项。参见 [DeepSeek-V3](https://arxiv.org/html/2412.19437v2)。
