---
title: "I.E.02 GRPO: Group Relative Policy Optimization"
permalink: ai/llm_training/llm_grpo_en
---

[[llm-grpo_zh|I.E.02 中文版]] · [[artificial-intelligence/llm-training/post-training/index|I.E.00 Post-training]] · [[llm-training-overview_en|I.C.01 LLM Training Overview]]

GRPO fine-tunes a language model without a learned critic: it samples a group of responses to the same prompt and scores each response relative to the rest of its group. This note covers the group-relative advantage, the objective, and what removing the critic does and does not change. GRPO modifies PPO, which is covered in [[llm-rl-fine-tuning-with-ppo_en|I.E.01 RL Fine-Tuning of LLMs with PPO]].

```mermaid
flowchart LR
    Prompt[Same prompt] --> Group[Group of sampled responses]
    Group --> Scores[Reward scores]
    Scores --> Adv[Group-normalized advantages]
    Group --> Ratio[Current / old action ratios]
    Reference[Reference policy] --> KL[KL regularization]
    Group --> KL
    Adv --> Loss[GRPO objective]
    Ratio --> Loss
    KL --> Loss
```

## 1. Group-relative advantages

Generate $G$ responses to the **same prompt**, assign scalar rewards $r_1,\ldots,r_G$, and define each response's advantage from its own reward:

$$
\bar r=\frac1G\sum_i r_i,\qquad
\hat A_i=\frac{r_i-\bar r}{\operatorname{std}(r_1,\ldots,r_G)+\varepsilon}.
$$

The advantage is each individual reward minus the mean, not the sum of the rewards minus the mean. The small stabilizer $\varepsilon$ in the denominator is an implementation choice; state which standard-deviation convention you use, and handle zero variance. A group whose rewards are all equal gets zero reward-based advantages: it supplies no relative preference signal. Rewards may come from rules, verifiers or a learned model.

## 2. The objective

The original outcome-supervised GRPO objective averages each response's token terms over the response length, then averages across responses:

$$
\mathcal J=\mathbb E\left[\frac1G\sum_{i=1}^G\frac1{|o_i|}
\sum_{t=1}^{|o_i|}\left(\min(\rho_{i,t}\hat A_i,
\operatorname{clip}(\rho_{i,t},1-\epsilon,1+\epsilon)\hat A_i)
-\beta\hat D_{KL,i,t}\right)\right].
$$

Here $o_i$ is the $i$-th response, and $\rho_{i,t}$ is the ratio of the current to the old policy's probability for its token $t$, as in [[llm-rl-fine-tuning-with-ppo_en#4.2 TRPO|I.E.01 PPO]]. The KL term regularizes against a **reference policy**, which is conceptually distinct from the old rollout policy. In the original formulation, the reference KL is a separate regularizer, not folded into the group normalization.

## 3. What removing the critic changes

GRPO removes the separately trained value estimator (the critic) by using group-relative rewards; it does not remove the need for rewards. Removing the critic saves its cost but adds group sampling, and it does not eliminate every optimization difficulty. Later variants may change the normalization or the KL treatment, so identify the variant when comparing results. See [DeepSeekMath](https://arxiv.org/html/2402.03300v3).
