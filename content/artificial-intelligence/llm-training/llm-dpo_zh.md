---
title: "I-B-10 DPO"
unlisted: true
permalink: ai/llm_training/llm_dpo_zh
---

[[llm-dpo_en|I-B-10 English]] · [[artificial-intelligence/llm-training/index|I-B LLM 训练]] · [[llm-training-overview_zh|I-B-01 LLM 训练总览]]

**DPO**（Direct Preference Optimization，直接偏好优化）用一批现成的回答对来训练语言模型。每一对里，人们喜欢其中一个回答，不要另一个。和 PPO 不同，DPO 不需要另外训练一个打分的模型（奖励模型）。这一篇一步一步地讲 DPO 的训练公式是从哪里来的，然后列出它背后的假设，以及实践中要注意的细节。用强化学习做微调见 [[llm-rl-fine-tuning-with-ppo_zh|I-B-08 用 PPO 对 LLM 做强化学习微调]]。

## 1. KL 正则化的奖励目标

出发点是用奖励来调整模型的常见目标：拿高分，但别离原来的模型太远。**KL 散度**（KL divergence）衡量两个概率分布有多不一样，$\beta$ 决定偏离多远要罚多重。固定一个 prompt $x$，设 $\beta>0$，把原来的（参考）模型叫 $\pi_{ref}$，并假设下面的归一化和 $Z(x)$ 是有限的。只考虑参考模型本来就可能给出的回答。目标是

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

**第 1 步：改写目标。** 把 $\pi^*$ 代入目标，合并对数项，得到

$$
J_x(\pi)=\beta\log Z(x)-\beta D_{KL}(\pi(\cdot|x)\|\pi^*(\cdot|x)).
$$

**第 2 步：读出最好的策略。** 奖励固定时，$Z(x)$ 和正在训练的模型无关。所以拿最高分，就等于让这个 KL 散度尽量小，而当 $\pi=\pi^*$ 时它最小。前提是任何分布都可以选。一个参数有限、训练方式有限的真实模型，不一定能走到那里。

## 3. 用策略表示奖励

**第 3 步：反过来写。** 不解 $\pi^*$，而是从这个公式解出奖励：

$$
r(x,y)=\beta\log\frac{\pi^*(y|x)}{\pi_{ref}(y|x)}+\beta\log Z(x).
$$

DPO 在这个公式里用正在训练的模型 $\pi_\theta$ 代替 $\pi^*$，得到一个由模型自己定义的奖励（隐式奖励）。这只是奖励的另一种写法。它并不能证明你现在手里的模型，已经是原奖励下最好的那个。

## 4. Bradley–Terry 模型与 DPO 损失

**第 4 步：给偏好建模。** **Bradley–Terry 模型** 是关于人们怎样在两个回答之间做选择的一个 *假设*：分数差越大，分高的回答越可能胜出。$\sigma$ 是 S 形的 sigmoid 函数，能把任何数变成一个概率。用它表示，胜者 $y_w$ 比败者 $y_l$ 更受偏好的概率是

$$
P(y_w\succ y_l|x)=\sigma(r(x,y_w)-r(x,y_l)).
$$

**第 5 步：合起来。** 把第 3 步的奖励代进去。两个回答属于同一个 prompt，所以相减时 $\beta\log Z(x)$ 项抵消了。这是关键：那个难算的 $Z(x)$ 消失了。最后，训练要让观察到的这些偏好出现的可能性尽量大，这样就得到 DPO 损失

$$
\mathcal L_{DPO}=-\mathbb E_{(x,y_w,y_l)}\log\sigma\left(
\beta\left[\log\frac{\pi_\theta(y_w|x)}{\pi_{ref}(y_w|x)}
-\log\frac{\pi_\theta(y_l|x)}{\pi_{ref}(y_l|x)}\right]\right).
$$

## 5. 实践细节与局限

一个回答的对数概率，是它每个 token 的对数概率之和，每个 token 都以它前面的 token 为条件。原始形式是把它们加起来，而不是按回答长度取平均。训练时只算回答的 token，不算 prompt 和填充（padding），并使用 `logsigmoid`，这样能避免舍入带来的麻烦。

[DPO](https://arxiv.org/html/2305.18290v3) 可以直接从一批现成的偏好对中学习，不用另外训练奖励模型。但真实的偏好数据并不会自动符合 Bradley–Terry 假设，而且数据和训练都有限，你不会得到和人类偏好“完美”吻合的结果。
