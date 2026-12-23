---
title: "I-B-04 Mixture of Experts"
permalink: ai/llm_training/llm_mixture_of_experts_en
---

[[llm-mixture-of-experts_zh|I-B-04 中文版]] · [[artificial-intelligence/llm-training/index|I-B LLM training]] · [[llm-training-overview_en|I-B-01 LLM Training Overview]]

A normal Transformer block sends every token through the same feed-forward network. A **mixture-of-experts** (MoE) layer replaces that one network with many smaller ones, called **experts**, plus a **router** that sends each token to just a few of them. It's like a hospital reception desk sending each patient to the right specialists. The model can then hold far more knowledge without doing more work per token.

This page covers what routing and shared experts do, and two ways to stop some experts getting all the work: an extra balancing penalty (Switch Transformers) and the penalty-free adjustment used in DeepSeek-V3.

```mermaid
flowchart LR
    T["Token representation"] --> R["Router: affinity scores"]
    R -->|"selected experts"| E["Routed experts"]
    T --> S["Shared experts: every token"]
    E --> O["Combined output"]
    S --> O
```

## 1. Routing and shared experts

The router gives each expert a score for the current token (its **affinity**) and picks the experts with the highest scores. Some designs also have **shared experts** that every token goes through. People sometimes call them "common-sense experts", but nothing in the design guarantees they learn anything like that.

## 2. Auxiliary balancing loss

If the router keeps choosing the same few experts, the others sit idle and learn nothing. One fix is to add an extra term to the training **loss** (the number training tries to make small) that grows when the load is uneven. For Switch-style routing, where each token goes to just one expert (top-1), the balancing loss is

$$
L_{\rm aux}=\alpha N\sum_{i=1}^N f_iP_i,
$$

Here $f_i$ is the share of tokens sent to expert $i$, and $P_i$ is the average probability the router gives it. This nudges the router towards using all experts evenly. It doesn't guarantee that the experts specialize in the same way or that the load ends up exactly equal. See [Switch Transformers](https://arxiv.org/abs/2101.03961).

## 3. Auxiliary-loss-free balancing in DeepSeek-V3

DeepSeek-V3 balances the load without that extra loss. Instead, each expert gets a small adjustment (a **bias**) that's added to its score only when **choosing** experts. Experts that are too busy get a lower bias and idle ones a higher one. It isn't simply a change applied to every score before the softmax: once the experts are chosen, their original, unadjusted scores decide how much each one's output counts. The report also describes a separate balancing term that works over each sequence. See [DeepSeek-V3](https://arxiv.org/html/2412.19437v2).
