---
title: "I.E.03 DPO：直接偏好优化"
unlisted: true
permalink: ai/llm_training/llm_dpo_zh
---

[[llm-dpo_en|I.E.03 English]] · [[artificial-intelligence/llm-training/post-training/index|I.E.00 后训练]] · [[llm-training-overview_zh|I.C.01 LLM 训练总览]]

DPO（Direct Preference Optimization）直接用离线的“优选回答 / 落选回答”对来训练语言模型，不必单独训练一个显式的奖励模型。本篇从 KL 正则化的奖励目标推导出 DPO 损失，再列出它背后的假设和实践中要注意的细节。基于强化学习的微调见 [[llm-rl-fine-tuning-with-ppo_zh|I.E.01 用 PPO 对 LLM 做强化学习微调]]。

## 1. KL 正则化的奖励目标

固定 prompt $x$，设 $\beta>0$，参考策略为 $\pi_{ref}$，且配分函数有限。在参考策略的支持集内，考虑

$$
J_x(\pi)=\mathbb E_{y\sim\pi(\cdot|x)}[r(x,y)]
-\beta D_{KL}(\pi(\cdot|x)\|\pi_{ref}(\cdot|x)).
$$

## 2. 最优策略

定义

$$
Z(x)=\sum_y\pi_{ref}(y|x)e^{r(x,y)/\beta},\qquad
\pi^*(y|x)=\frac{\pi_{ref}(y|x)e^{r(x,y)/\beta}}{Z(x)}.
$$

代入并合并对数项，得到

$$
J_x(\pi)=\beta\log Z(x)-\beta D_{KL}(\pi(\cdot|x)\|\pi^*(\cdot|x)).
$$

对于固定奖励，$Z(x)$ 与待优化策略无关，因此最大化原目标等价于最小化这个 KL。若允许在完整分布空间中优化，最优解为 $\pi^*$；受参数化模型和训练过程限制，实际不一定能达到它。

## 3. 用策略表示奖励

反解奖励：

$$
r(x,y)=\beta\log\frac{\pi^*(y|x)}{\pi_{ref}(y|x)}+\beta\log Z(x).
$$

DPO 用策略 $\pi_\theta$ 参数化隐式奖励。这里是奖励的重新参数化，并不是证明任意当前策略都已经等于原奖励的最优策略。

## 4. Bradley–Terry 模型与 DPO 损失

采用 Bradley–Terry **建模假设**，偏好概率为

$$
P(y_w\succ y_l|x)=\sigma(r(x,y_w)-r(x,y_l)).
$$

同一 prompt 下的两个回答相减，消去了仅依赖 $x$ 的项，于是得到

$$
\mathcal L_{DPO}=-\mathbb E_{(x,y_w,y_l)}\log\sigma\left(
\beta\left[\log\frac{\pi_\theta(y_w|x)}{\pi_{ref}(y_w|x)}
-\log\frac{\pi_\theta(y_l|x)}{\pi_{ref}(y_l|x)}\right]\right).
$$

## 5. 实践细节与局限

回答的对数概率是回答中各 token 条件对数概率之和；原始形式不是按回答长度取平均。训练时要正确屏蔽 prompt 和 padding，并使用数值稳定的 `logsigmoid`。

[DPO](https://arxiv.org/html/2305.18290v3) 可以直接使用离线偏好对，不必单独训练一个显式奖励模型。但偏好数据并不天然满足 Bradley–Terry 假设，有限数据和优化也不保证得到“完美人类偏好分布”。
