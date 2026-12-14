---
title: "I.E.02 GRPO：组相对策略优化"
unlisted: true
permalink: ai/llm_training/llm_grpo_zh
---

[[llm-grpo_en|I.E.02 English]] · [[artificial-intelligence/llm-training/post-training/index|I.E.00 后训练]] · [[llm-training-overview_zh|I.C.01 LLM 训练总览]]

GRPO（Group Relative Policy Optimization）在没有学习型 critic 的情况下微调语言模型：它对同一个 prompt 采样一组回答，再用每个回答相对于组内其他回答的表现来打分。本篇介绍组相对优势、目标函数，以及去掉 critic 改变了什么、没有改变什么。GRPO 是在 PPO 基础上的修改，PPO 见 [[llm-rl-fine-tuning-with-ppo_zh|I.E.01 用 PPO 对 LLM 做强化学习微调]]。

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

对**同一个 prompt** 生成 $G$ 个回答，给出标量奖励 $r_1,\ldots,r_G$，并用每个回答自己的奖励定义它的优势：

$$
\bar r=\frac1G\sum_i r_i,\qquad
\hat A_i=\frac{r_i-\bar r}{\operatorname{std}(r_1,\ldots,r_G)+\varepsilon}.
$$

优势是每个回答各自的奖励减去均值，而不是奖励之和减去均值。分母中很小的稳定项 $\varepsilon$ 是实现上的选择；要说明采用哪种标准差约定，并处理方差为零的情况。如果一组的奖励全都相等，基于奖励的优势就都为零：这一组不提供任何相对偏好信号。奖励可以来自规则、验证器或学习得到的模型。

## 2. 目标函数

最初的结果监督（outcome-supervised）GRPO 目标先在每个回答内部按回答长度对各 token 项取平均，再对各个回答取平均：

$$
\mathcal J=\mathbb E\left[\frac1G\sum_{i=1}^G\frac1{|o_i|}
\sum_{t=1}^{|o_i|}\left(\min(\rho_{i,t}\hat A_i,
\operatorname{clip}(\rho_{i,t},1-\epsilon,1+\epsilon)\hat A_i)
-\beta\hat D_{KL,i,t}\right)\right].
$$

其中 $o_i$ 是第 $i$ 个回答，$\rho_{i,t}$ 是它第 $t$ 个 token 上当前策略与旧策略的概率比率，与 [[llm-rl-fine-tuning-with-ppo_zh#4.2 TRPO|I.E.01 PPO]] 中相同。KL 项针对的是**参考策略**做正则化，参考策略在概念上不同于采样时的旧策略。在最初的表述中，参考 KL 是一个单独的正则项，并没有并入组内归一化。

## 3. 去掉 critic 改变了什么

GRPO 用组相对奖励去掉了单独训练的价值估计器（critic），但并没有去掉对奖励的需要。去掉 critic 省下了它的开销，却增加了成组采样，也不能消除所有优化上的困难。后来的变体可能改变归一化方式或 KL 的处理方式，所以比较结果时要说明是哪种变体。参见 [DeepSeekMath](https://arxiv.org/html/2402.03300v3)。
