---
title: "I.C.04 Mixture of Experts: Routing and Load Balancing"
permalink: ai/llm_training/llm_mixture_of_experts_en
---

[[llm-mixture-of-experts_zh|I.C.04 中文版]] · [[artificial-intelligence/llm-training/architecture/index|I.C.00 Model architecture]] · [[llm-training-overview_en|I.C.01 LLM Training Overview]]

A mixture-of-experts (MoE) layer replaces one feed-forward network with several expert subnetworks and a router that sends each token to a few of them. This note covers what routing and shared experts do, and two ways to keep the experts evenly loaded: an auxiliary balancing loss (Switch Transformers) and the auxiliary-loss-free bias of DeepSeek-V3.

```mermaid
flowchart LR
    T["Token representation"] --> R["Router: affinity scores"]
    R -->|"selected experts"| E["Routed experts"]
    T --> S["Shared experts: every token"]
    E --> O["Combined output"]
    S --> O
```

## 1. Routing and shared experts

Mixture-of-experts routing selects expert subnetworks for each token. Shared experts can process every token; describing them as guaranteed "common-sense experts" assigns them a meaning that the architecture does not establish.

## 2. Auxiliary balancing loss

For Switch-style top-1 routing, a balancing loss is

$$
L_{\rm aux}=\alpha N\sum_{i=1}^N f_iP_i,
$$

where $f_i$ is the fraction of tokens assigned to expert $i$ and $P_i$ is its average router probability. This encourages balanced usage; it does not guarantee identical specialization or an equal realized load. See [Switch Transformers](https://arxiv.org/abs/2101.03961).

## 3. Auxiliary-loss-free balancing in DeepSeek-V3

DeepSeek-V3 balances the load without an auxiliary loss by adjusting a per-expert bias that is used only for **selection**: overloaded experts receive a lower bias, underloaded experts a higher one. The bias is not simply a universal "before softmax" modification: the unmodified affinity scores determine the mixture weights of the selected experts. The report also describes a separate, sequence-wise balancing term. See [DeepSeek-V3](https://arxiv.org/html/2412.19437v2).
