---
title: "I-B-08 PPO 强化学习微调"
unlisted: true
permalink: ai/llm_training/llm_rl_fine_tuning_with_ppo_zh
---

[[llm-rl-fine-tuning-with-ppo_en|I-B-08 English]] · [[artificial-intelligence/llm-training/index|I-B LLM 训练]] · [[llm-training-overview_zh|I-B-01 LLM 训练总览]]

把生成的每个 token 当作一个动作、用奖励给回答打分，就可以用强化学习微调语言模型。本篇建立这种视角，介绍优势估计（GAE）和 critic 的目标、从普通策略梯度经 TRPO 到 PPO 的演进、一轮完整的 PPO 采样与更新，以及计算损失的 PyTorch 函数。一般的强化学习背景见 [[rl-policy-gradient-and-actor-critic_zh|I-A-04 策略梯度与 Actor-Critic]]；[[llm-grpo_zh|I-B-09 GRPO]] 去掉了 critic，[[llm-dpo_zh|I-B-10 DPO]] 则不经强化学习、直接从偏好对中学习。

## 1. 把 token 当作动作

对于 prompt $x$ 和回答 token $y_0,\ldots,y_{T-1}$，状态是 $s_t=(x,y_{<t})$，动作是 $a_t=y_t$，下一个状态是在末尾追加这个 token。终止可以由 EOS 触发；人为设置的生成长度上限需要明确约定是终止还是截断。

当初始分布和状态转移都与 $\theta$ 无关时，轨迹 $\tau=(s_0,a_0,\ldots,s_{T-1},a_{T-1},s_T)$ 的概率为

$$
P_\theta(\tau)=\rho_0(s_0)\prod_{t=0}^{T-1}\pi_\theta(a_t\mid s_t)p(s_{t+1}\mid s_t,a_t),
$$

并且

$$
J(\theta)=\mathbb E_{\tau\sim\pi_\theta}[R(\tau)],\qquad
\nabla_\theta\log P_\theta(\tau)=\sum_{t=0}^{T-1}\nabla_\theta\log\pi_\theta(a_t\mid s_t).
$$

这里 $T$ 是轨迹中的动作个数，不是可选动作的个数。因此，对于与参数无关的轨迹奖励，$\nabla_\theta\mathbb E[R(\tau)]=\mathbb E[R(\tau)\nabla_\theta\log P_\theta(\tau)]$；每一步的推导见 [[rl-policy-gradient-and-actor-critic_zh#3.1 从目标函数到估计量|I-A-04 推导]]。如果某个奖励项显式依赖 $\theta$，它的导数需要单独处理。对于有限长度的语言模型回答，$\gamma=1$ 是常见约定，而不是普遍规则。

## 2. 优势估计与 GAE

价值 $V$、动作价值 $Q$ 和优势 $A=Q-V$ 的定义见 [[rl-mdp-and-bellman-equations_zh#3. 价值函数与优势|I-A-01 价值函数与优势]]。下文中 $r_{t+1}$ 是紧随动作 $a_t$ 的奖励；有些文献把同一个奖励写作 $r_t$。

对于终止前的 $n$ 步，终止状态的价值 $V=0$：

$$
\hat A_t^{(n)}=\sum_{k=0}^{n-1}\gamma^k r_{t+k+1}+\gamma^nV_{\rm old}(s_{t+n})-V_{\rm old}(s_t)
=\sum_{k=0}^{n-1}\gamma^k\delta_{t+k},
$$

其中 $\delta_t=r_{t+1}+\gamma V_{\rm old}(s_{t+1})-V_{\rm old}(s_t)$。这个估计沿中间步骤累加的是**奖励**，只在末尾自举一次；中间项并不是一连串价值估计之和。对于长度为 $T$ 的采样轨迹，广义优势估计（GAE）为

$$
\hat A_t^{\rm GAE}=\sum_{l=0}^{T-t-1}(\gamma\lambda)^l\delta_{t+l},
\qquad \hat G_t=\hat A_t^{\rm GAE}+V_{\rm old}(s_t).
$$

在真正的终止状态，自举值取零；在非终止的截断处，使用合适的续接价值估计。无穷项的加权 $n$ 步表达式使用权重 $(1-\lambda)\lambda^{n-1}$；有限项的混合需要最后的剩余权重，而不只是截断的几何级数。GAE 本身并不要求学习得到的奖励模型：奖励也可以来自规则或验证器。参见 [GAE](https://arxiv.org/html/1506.02438v6)。

## 3. Critic 的目标

**critic** 预测回报。它的回归使用第 2 节中冻结的目标 $\hat G_t$：

$$
L_V(\psi)=\mathbb E_t[(V_\psi(s_t)-\operatorname{stopgrad}(\hat G_t))^2].
$$

在这次更新中，目标必须保持固定。如果不断开梯度而写成 $(V_\psi-(\hat A+V_\psi))^2$，两边就是同一个可微的 $V_\psi$：价值预测被抵消，梯度是错误的。

## 4. 从 VPG 到 TRPO 再到 PPO

### 4.1 普通策略梯度（VPG）

对于不打折扣的有限回合，基于优势的估计量为

$$
\hat g=\sum_{t=0}^{T-1}\nabla_\theta\log\pi_\theta(a_t\mid s_t)\hat A_t.
$$

VPG 最大化的是这个以固定优势加权的采样对数概率目标。对于折扣的起始状态目标，相应的轨迹表达式还要乘上外层的 $\gamma^t$ 因子（[[rl-policy-gradient-and-actor-critic_zh#3. REINFORCE 与对数导数技巧|I-A-04 REINFORCE]]）。依赖状态的基线可以降低方差而不使精确的策略梯度产生偏差；近似的优势估计则可能引入偏差。在 actor 更新中，优势被当作固定目标。步长和估计噪声会影响稳定性。

### 4.2 TRPO

用 $\pi_{\rm old}$ 采集的数据，定义比率 $\rho_t(\theta)=\pi_\theta(a_t\mid s_t)/\pi_{\rm old}(a_t\mid s_t)$。TRPO 在平均 KL 约束下优化一个局部的重要性比率替代目标：

$$
\max_\theta\;\mathbb E_{t\sim\pi_{\rm old}}[\rho_t(\theta)\hat A_t],
\qquad\text{subject to }\mathbb E_t[D_{KL}(\pi_{\rm old}(\cdot\mid s_t)\|\pi_\theta(\cdot\mid s_t))]\le\delta.
$$

这里使用的是旧策略采到的状态，以及近似的优化过程。动作比率并不能把旧的状态分布精确地变换成新的状态分布，实际使用的平均 KL 约束也不是无条件的单调改进保证。实际的 TRPO 只是近似它在理论上的信赖域更新，单靠动作比率也不能证明可以任意复用旧数据。参见 [TRPO](https://arxiv.org/abs/1502.05477)。

### 4.3 PPO

PPO 的裁剪（clipped）策略目标为

$$
L^{\rm CLIP}=\mathbb E_t[\min(\rho_t\hat A_t,\operatorname{clip}(\rho_t,1-\epsilon,1+\epsilon)\hat A_t)].
$$

**actor** 最小化 $\mathcal L_{actor}=-L^{\rm CLIP}$。完整的损失再加上第 3 节中加权的 critic 损失，并可选地加上负的熵奖励项。裁剪限制的是替代目标的激励；它**不是**对每个概率比率或 KL 散度的硬性约束，也不保证单调改进。$\epsilon$ 是需要调节的超参数。PPO 是广泛使用的方法，但不是 LLM 对齐的唯一标准。参见 [PPO](https://arxiv.org/abs/1707.06347)。

## 5. 一轮 PPO 采样与更新

要区分以下几个模型和概念：

| 组成部分 | 作用 |
|---|---|
| 当前 actor | 正在优化的策略 |
| 旧策略 | 生成这批采样的策略；保存它的 token 对数概率 |
| 参考策略 | 通常是用于正则化的固定锚点，与旧策略不同 |
| 奖励来源 | 学习得到的奖励模型、验证器或基于规则的评分 |
| Critic | 从每个前缀出发的、经过塑形的未来期望回报，而不只是下一个 token 的奖励 |

对于采样动作的对数概率 $\ell_t^{\rm old}$ 和 $\ell_t^{\rm ref}$，采样阶段塑形奖励的一种约定是

$$
\tilde r_{t+1}=r_{t+1}-\beta(\ell_t^{\rm old}-\ell_t^{\rm ref}).
$$

采样得到的对数比率可能为负；它在旧策略动作上的期望，就是该状态下的 $D_{KL}(\pi_{\rm old}\|\pi_{\rm ref})$。标量的结果评分放在回答最后一个有效 token 上，而不是放在每个 token 上。

```mermaid
flowchart TD
    Prompt["Prompt"] --> Rollout["旧策略采样回答"]
    Rollout --> Stored["保存 token 和旧动作的对数概率"]
    Rollout --> Reward["奖励评分"]
    Rollout --> Reference["参考策略的动作对数概率"]
    Rollout --> Critic["旧的价值估计"]
    Stored --> Shaped["塑形后的逐 token 奖励"]
    Reward --> Shaped
    Reference --> Shaped
    Shaped --> GAE["GAE 和固定的回报目标"]
    Critic --> GAE
    GAE --> Update["小批量更新 actor 和 critic"]
    Stored --> Update
    Update --> Rollout
```

采样时不计算梯度，先算好并保存固定的优势和回报目标，然后在每次小批量更新时重新计算当前策略的对数概率和价值。在多个 PPO epoch 之间，旧的对数概率保持不变。每次更新前清空梯度。参考策略的对数概率、优势和目标都要断开梯度。

## 6. PyTorch 损失函数工具

这些函数实现的是数值计算部分，**不是完整的训练器**。它们假设张量都是有限值、一行之内不会重置回合，并且回答掩码采用右侧填充、每个序列至少有一个有效 token。`bootstrap` 在真正的终止处为零，在截断处可以非零。任何价值或 logits 都不能透过模型的因果掩码读取未来的回答 token。

```python
import torch
import torch.nn.functional as F


def action_log_probs(logits, token_ids):
    # 完整的 prompt+response：位置 j 的 logits 预测第 j+1 个 token。
    # 输出：[batch, sequence_length - 1]，尚未按回答掩码筛选。
    return F.log_softmax(logits[:, :-1].float(), dim=-1).gather(
        -1, token_ids[:, 1:].unsqueeze(-1)
    ).squeeze(-1)


@torch.no_grad()
def gae_returns(rewards, old_values, mask, bootstrap, gamma=1.0, lam=0.95):
    # rewards/old_values/mask：[B, T]，只包含回答部分的位置。
    mask = mask.bool()
    if not mask.any(dim=1).all():
        raise ValueError("Each response must contain at least one valid token")
    if (mask[:, 1:] & ~mask[:, :-1]).any():
        raise ValueError("Expected right padding with no gaps")
    advantages = torch.zeros_like(rewards)
    running = torch.zeros_like(bootstrap)
    next_value = bootstrap.clone()
    for t in range(rewards.shape[1] - 1, -1, -1):
        valid = mask[:, t]
        delta = rewards[:, t] + gamma * next_value - old_values[:, t]
        candidate = delta + gamma * lam * running
        running = torch.where(valid, candidate, running)
        advantages[:, t] = torch.where(valid, running, 0.0)
        next_value = torch.where(valid, old_values[:, t], next_value)
    returns = torch.where(mask, advantages + old_values, 0.0)
    return advantages, returns


def ppo_loss(new_logps, old_logps, advantages, new_values, returns,
             mask, clip_eps=0.2, value_weight=0.5):
    # 所有输入均为 [B, T]，与采样得到的回答动作对齐。
    mask = mask.bool()
    if not mask.any():
        raise ValueError("No valid response tokens")
    # 先筛选再求指数：填充位置的 logp 不进入损失。
    ratio = (new_logps[mask] - old_logps.detach()[mask]).exp()
    adv = advantages.detach()[mask]
    actor = -torch.minimum(
        ratio * adv, ratio.clamp(1 - clip_eps, 1 + clip_eps) * adv
    ).mean()
    critic = (new_values[mask] - returns.detach()[mask]).square().mean()
    return actor + value_weight * critic, actor, critic
```

回答掩码要与**右移一位**的下一个 token 目标对齐。单独的 `log_softmax` 形状仍是 `[B,L,V]`；`gather` 取出被采样的动作，并去掉词表维度。如果 EOS 属于回答，就把它当作有效 token。这个例子对所有有效 token 做全局平均，所以较长的回答权重更大；按每个回答分别平均是另一种选择。

2026-12-11 用 PyTorch 2.15.0（CPU）在一个右侧填充的小批量上验证过：`gae_returns` 与手算的 GAE 一致，`action_log_probs` 返回形状 `[batch, sequence_length - 1]`，`ppo_loss` 能在对齐后的张量上运行。
