---
title: "I-B-05 多 token 预测"
unlisted: true
permalink: ai/llm_training/llm_multi_token_prediction_zh
---

[[llm-multi-token-prediction_en|I-B-05 English]] · [[artificial-intelligence/llm-training/index|I-B LLM 训练]] · [[llm-training-overview_zh|I-B-01 LLM 训练总览]]

语言模型平常只被训练去猜下一个 token。**多 token 预测**（multi-token prediction，MTP）训练它把接下来的几个 token 也一起猜。

这一篇先区分 MTP 和一个听起来相似的提速技巧：推测解码。然后介绍一个没有测试过的研究设想：在同一个共享模型上，同时放 MTP 和一个估计“当前局面有多好”的价值头。最后讲这个设想需要怎样检验。策略和 critic 共用一个模型的一般讨论见 [[rl-policy-gradient-and-actor-critic_zh#6. 共享网络还是分离网络|I-A-04 策略梯度与 Actor-Critic]]。

## 1. MTP 与推测解码

**多 token 预测（MTP）** 在训练时加上额外的输出（**头**，head），用来猜更靠后的 token。**推测解码**（speculative decoding）是一种让模型更快生成文字的办法：先用便宜的东西提出几个 token，再让主（目标）模型一次性把它们全部检查一遍。用一个更小的“草稿”模型（draft model）来提建议，是其中一种做法。两者是不同的概念，不过 MTP 头也可以用来提建议。要让输出的随机性和目标模型自己单独写时完全一样，检查时需要一条严谨的“接受或纠正”规则，而不是简单地“看起来合理就接受”。来源：[MTP](https://arxiv.org/abs/2404.19737)、[推测解码](https://arxiv.org/abs/2211.17192)。

## 2. 研究设想：共享主干、价值头与 MTP 损失

“把 MTP 当作隐藏的 critic”这个想法，是一个 **没有测试过的设计设想**，不是这些笔记能证明的已发表方法。加一个输出单个价值数字的头，仍然是在加一个 critic，哪怕它和主模型共用主干、不是单独的模型。光是猜未来的 token，并不等于在学习价值。

几个术语：**前缀**（prefix）$s_t$ 是到目前为止的文字，**动作**（action）$a_t$ 是下一个 token，**奖励**（reward）$r$ 是一个分数，**价值**（value）$V(s_t)$ 估计从这里往后预计能拿到多少奖励。一个合理的起步设计是把 $V_\psi(s_t)$ 定义为 **当前** 前缀的价值，再用一份更新得很慢的副本 $V_{\bar\psi}$ 来算目标：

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

上面写的 actor 项，假设用的是当前模型刚采样出来的新数据。如果在同一批数据上更新好几次，就需要适当的修正，比如 PPO 用的那种。token 损失需要有真实的目标 token 来比较。而如果你去掉 actor 项，就再也没有任何东西真正推动模型去拿更高的奖励了。

```text
prefix s_t -> shared backbone -> policy head -> action a_t
                            -> value head  -> V(s_t)
                            -> MTP heads   -> future-token predictions
next prefix s_(t+1) -> value estimate -> detached TD target for V(s_t)
```

上图（英文）：前缀 $s_t$ 经共享主干后分别进入策略头（输出动作 $a_t$）、价值头（输出 $V(s_t)$）和 MTP 头（输出未来 token 的预测）；下一个前缀 $s_{t+1}$ 的价值估计，就是 $V(s_t)$ 的 TD 目标（已断开梯度）。

如果某个往前看的头声称预测的是 $V(s_{t+k})$，你就得说清楚：它是拿到了某些具体的未来 token，还是对所有可能的未来 token 取平均。在这些 token 被选出来之前，它不可能知道实际会出现哪段未来的文字。

## 3. 稳定性与评估

让目标副本保持更新有两种办法。移动平均 $\bar\psi\leftarrow\tau\psi+(1-\tau)\bar\psi$ 每一步都掺进一点新的权重。这和每隔一段时间把全部权重复制一遍不一样。如果底下共享的模型还在变，只复制价值头或 MTP 头并不能让目标保持不动。一个小的输出层很便宜，但完整的 MTP 模块可能包含大量的 Transformer 计算；具体多少取决于设计。

和两个完整的模型相比，这个设想也许能省内存，但省多少、学得好不好，都需要实际测量。用别的估计来估计价值（**自举**，bootstrapping）并不能准确告诉你是哪个 token 挣到了奖励，MTP 也不保证规划更好或训练噪声更小。不存在一个被证明的“黄金”损失比例，也没有普遍的理由把价值权重固定为 `0.1`。

应该拿它和共享模型上的标准 actor-critic，以及合适的 PPO 或 GRPO 设置做比较（[[llm-rl-fine-tuning-with-ppo_zh|I-B-08 PPO]]、[[llm-grpo_zh|I-B-09 GRPO]]）。要测量的有：奖励、留出的测试文字上的语言质量、价值估计的准确度、内存用量和速度。在声称有任何好处之前，先做 **消融实验**（ablation）：一次只改一样，关掉 MTP 损失、换一种目标更新方式、改变损失权重，看看每一部分到底贡献了什么。
