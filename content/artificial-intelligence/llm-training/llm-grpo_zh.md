---
title: "I-B-09 GRPO"
unlisted: true
permalink: ai/llm_training/llm_grpo_zh
---

[[llm-grpo_en|I-B-09 English]] · [[artificial-intelligence/llm-training/index|I-B LLM 训练]] · [[llm-training-overview_zh|I-B-01 LLM 训练总览]]

**GRPO**（Group Relative Policy Optimization，组相对策略优化）靠打分来改进语言模型，但不用另外训练一个预测分数的模型（critic）。对每个 prompt，它让模型写出一组回答，给它们全部打分，再看每个回答和同组其他回答相比怎么样。这就像按全班成绩排名来给分。这一篇讲组相对的 **优势**（advantage，一个回答比平均好多少）、训练目标，以及去掉 critic 改变了什么、没有改变什么。GRPO 是 PPO 的一个变体，PPO 见 [[llm-rl-fine-tuning-with-ppo_zh|I-B-08 用 PPO 对 LLM 做强化学习微调]]。

```mermaid
flowchart LR
    Prompt["同一个 prompt"] --> Group["一组采样回答"]
    Group --> Scores["奖励评分"]
    Scores --> Adv["组内归一化的优势"]
    Group --> Ratio["当前策略 / 旧策略的动作比率"]
    Reference["参考策略"] --> KL["KL 正则化"]
    Group --> KL
    Adv --> Loss["GRPO 目标"]
    Ratio --> Loss
    KL --> Loss
```

## 1. 组相对优势

对 **同一个 prompt** 生成 $G$ 个回答，给每个回答一个分数（奖励）$r_1,\ldots,r_G$。每个回答的优势，是它自己的分数减去这一组的平均分，再除以分数的分散程度（标准差）：

$$
\bar r=\frac1G\sum_i r_i,\qquad
\hat A_i=\frac{r_i-\bar r}{\operatorname{std}(r_1,\ldots,r_G)+\varepsilon}.
$$

优势用的是每个回答自己的分数减去平均分，而不是所有分数的总和减去平均分。分母里那个很小的 $\varepsilon$ 只是为了防止除以零，取多大由你决定。要说清楚你用哪种方法算标准差，并处理所有分数都相等的情况。这时每个优势都是零，所以这一组完全没告诉模型哪个回答更好。分数可以来自固定的规则、自动检查程序，或者一个训练出来的模型。

## 2. 目标函数

在最初的 GRPO 里，每个回答在最后得到一个分数，训练目标先在每个回答的 token 上取平均，再在各个回答之间取平均：

$$
\mathcal J=\mathbb E\left[\frac1G\sum_{i=1}^G\frac1{|o_i|}
\sum_{t=1}^{|o_i|}\left(\min(\rho_{i,t}\hat A_i,
\operatorname{clip}(\rho_{i,t},1-\epsilon,1+\epsilon)\hat A_i)
-\beta\hat D_{KL,i,t}\right)\right].
$$

其中 $o_i$ 是第 $i$ 个回答，$\rho_{i,t}$ 比较的是：第 $t$ 个 token 在现在的模型下有多大可能，和在写出这个回答的那个模型下有多大可能，与 [[llm-rl-fine-tuning-with-ppo_zh#4.2 TRPO|I-B-08 PPO]] 中一样。截断（clip）让每次更新都很小。KL 项是一个惩罚，防止模型偏离一个固定的 **参考策略**（reference policy）太远。它和写出这些回答的旧模型是两回事。在最初的版本里，这个惩罚是单独的一项，并没有混进组内打分里。

## 3. 去掉 critic 改变了什么

GRPO 通过在每组内部比较回答，去掉了单独训练的分数预测器（critic）。但它仍然需要分数。去掉 critic 省下了训练它的开销，可是每个 prompt 都要写出一整组回答，这又多花了成本，而且常见的训练问题也不会全部消失。后来的版本可能会改变分数的归一化方式或 KL 惩罚的做法，所以比较结果时要说明你指的是哪个版本。参见 [DeepSeekMath](https://arxiv.org/html/2402.03300v3)。
