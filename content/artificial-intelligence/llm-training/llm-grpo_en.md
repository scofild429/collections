---
title: "I-B-09 GRPO"
permalink: ai/llm_training/llm_grpo_en
---

[[llm-grpo_zh|I-B-09 中文版]] · [[artificial-intelligence/llm-training/index|I-B LLM training]] · [[llm-training-overview_en|I-B-01 LLM Training Overview]]

**GRPO** (Group Relative Policy Optimization) improves a language model using scores, without training a separate model (a critic) to predict those scores. For each prompt, it lets the model write a group of answers, scores them all, and rates each answer by how it compares with the rest of its group. It's like grading on a curve.

This page covers the group-relative **advantage** (how much better than average an answer is), the training goal, and what dropping the critic does and doesn't change. GRPO is a variation on PPO, which is covered in [[llm-rl-fine-tuning-with-ppo_en|I-B-08 RL Fine-Tuning of LLMs with PPO]].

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

Generate $G$ answers to the **same prompt** and give each one a score (reward) $r_1,\ldots,r_G$. Each answer's advantage is its own score minus the group's average, divided by how spread out the scores are (the standard deviation):

$$
\bar r=\frac1G\sum_i r_i,\qquad
\hat A_i=\frac{r_i-\bar r}{\operatorname{std}(r_1,\ldots,r_G)+\varepsilon}.
$$

The advantage uses each answer's own score minus the average, not the total of all scores minus the average. The tiny $\varepsilon$ below the line just prevents dividing by zero, and its value is up to you. Say which way of computing the standard deviation you use, and handle the case where all scores are equal. In that case every advantage is zero, so the group teaches the model nothing about which answer was better. Scores can come from fixed rules, from automatic checkers or from a trained model.

## 2. The objective

In the original GRPO, where each answer gets one score at the end, the training goal averages over the tokens of each answer first, then over the answers:

$$
\mathcal J=\mathbb E\left[\frac1G\sum_{i=1}^G\frac1{|o_i|}
\sum_{t=1}^{|o_i|}\left(\min(\rho_{i,t}\hat A_i,
\operatorname{clip}(\rho_{i,t},1-\epsilon,1+\epsilon)\hat A_i)
-\beta\hat D_{KL,i,t}\right)\right].
$$

Here $o_i$ is the $i$-th answer, and $\rho_{i,t}$ compares how likely token $t$ is under the model now versus under the model that wrote the answer, as in [[llm-rl-fine-tuning-with-ppo_en#4.2 TRPO|I-B-08 PPO]]. The clip keeps each update small. The KL term is a penalty for drifting too far from a fixed **reference policy**. That's a different thing from the older model that wrote the answers. In the original version, this penalty is a separate term, not mixed into the group scoring.

## 3. What removing the critic changes

GRPO gets rid of the separately trained score predictor (the critic) by comparing answers within each group. It still needs scores. Dropping the critic saves the cost of training it, but writing a whole group of answers for every prompt costs extra, and the usual training problems don't all go away. Later versions may change how scores are normalized or how the KL penalty works, so say which version you mean when you compare results. See [DeepSeekMath](https://arxiv.org/html/2402.03300v3).
