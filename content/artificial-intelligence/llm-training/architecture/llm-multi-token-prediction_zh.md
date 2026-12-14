---
title: "I.C.05 多 token 预测"
unlisted: true
permalink: ai/llm_training/llm_multi_token_prediction_zh
---

[[llm-multi-token-prediction_en|I.C.05 English]] · [[artificial-intelligence/llm-training/architecture/index|I.C.00 模型架构]] · [[llm-training-overview_zh|I.C.01 LLM 训练总览]]

多 token 预测（multi-token prediction，MTP）训练模型预测之后的多个 token，而不只是下一个。本篇先区分 MTP 与推测解码，再介绍一个尚未验证的研究设想：在共享主干上同时放置 MTP 头和价值头，以及这种设想需要如何评估。actor-critic 共享主干的一般讨论见 [[rl-policy-gradient-and-actor-critic_zh#6. 共享网络还是分离网络|I.B.02 策略梯度与 Actor-Critic]]。

## 1. MTP 与推测解码

**多 token 预测（MTP）** 额外训练对未来 token 的预测。**推测解码**（speculative decoding）先提出候选 token，再由目标模型验证；用较小的草稿模型（draft model）生成候选只是其中一种做法。两者是不同的概念，尽管 MTP 头可以为推测解码提供候选。要保持目标模型的采样分布，需要正确的拒绝与修正采样，而不是简单地“看起来合理就接受”。来源：[MTP](https://arxiv.org/abs/2404.19737)、[推测解码](https://arxiv.org/abs/2211.17192)。

## 2. 研究设想：共享主干、价值头与 MTP 损失

“把 MTP 当作隐式 critic”的想法是一个**尚未验证的设计设想**，不是这些笔记所确立的已发表算法。即使没有单独的 critic 主干，加上标量价值头也仍然引入了一个 critic。单靠 MTP 的 token 预测并不是价值学习。

一个自洽的基线设计把 $V_\psi(s_t)$ 定义为**当前**前缀的价值。使用目标估计 $V_{\bar\psi}$：

$$
y_t=r_{t+1}+\gamma(1-d_t)V_{\bar\psi}(s_{t+1}),\qquad
\hat A_t=\operatorname{stopgrad}(y_t-V_\psi(s_t)),
$$

$$
L_{\rm actor}=-\hat A_t\log\pi_\theta(a_t\mid s_t),\qquad
L_V=(V_\psi(s_t)-\operatorname{stopgrad}(y_t))^2,
$$

$$
L=L_{\rm actor}+c_VL_V+c_{\rm MTP}L_{\rm MTP}+c_{\rm LM}L_{\rm LM}.
$$

上面直接写出的 actor 项假设使用了恰当采样的新数据；若要重复更新，需要有依据的异策略处理或 PPO 式处理。token 损失需要明确的监督目标。仅仅去掉 actor 项，本身并不能实现基于策略梯度的奖励优化。

```text
prefix s_t -> shared backbone -> policy head -> action a_t
                            -> value head  -> V(s_t)
                            -> MTP heads   -> future-token predictions
next prefix s_(t+1) -> value estimate -> detached TD target for V(s_t)
```

上图（英文）：前缀 $s_t$ 经共享主干后分别进入策略头（输出动作 $a_t$）、价值头（输出 $V(s_t)$）和 MTP 头（输出未来 token 的预测）；下一个前缀 $s_{t+1}$ 的价值估计构成 $V(s_t)$ 的、已断开梯度的 TD 目标。

如果某个前瞻头声称预测的是 $V(s_{t+k})$，就要说明它是以采样得到的未来 token 为条件，还是对它们取边缘分布。在这些动作发生之前，它不可能知道实际出现的未来前缀。

## 3. 稳定性与评估

指数移动平均 $\bar\psi\leftarrow\tau\psi+(1-\tau)\bar\psi$ 与定期硬复制不同。如果共享主干还在变化，只复制价值头或 MTP 头并不能冻结它的目标函数。一个小的输出层很便宜，但完整的 MTP 模块可能包含相当多的 Transformer 计算；它的规模取决于架构。

与两个完整主干相比，这个设想也许能节省内存，但节省多少、学习质量如何，都需要实测。自举并不能准确揭示是哪个 token 导致了奖励，MTP 也不保证更好的规划或更低的方差。不存在公认的“黄金”损失比例，也没有普遍的理由把价值系数固定为 `0.1`。

应当与标准的共享主干 actor-critic 以及合适的 PPO 或 GRPO 基线比较（[[llm-rl-fine-tuning-with-ppo_zh|I.E.01 PPO]]、[[llm-grpo_zh|I.E.02 GRPO]]）。测量奖励、留出集上的语言质量、价值校准、内存和吞吐量。在声称有收益之前，先对 MTP 损失、目标更新策略和损失权重做消融实验。
