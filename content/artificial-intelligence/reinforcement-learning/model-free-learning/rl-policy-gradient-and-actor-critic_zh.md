---
title: "I.B.02 策略梯度与 Actor-Critic"
unlisted: true
permalink: ai/reinforcement_learning/rl_policy_gradient_and_actor_critic_zh
---

[[rl-policy-gradient-and-actor-critic_en|I.B.02 English]] · [[artificial-intelligence/reinforcement-learning/model-free-learning/index|I.B.00 无模型学习]] · [[artificial-intelligence/reinforcement-learning/index|I.A–B.– 强化学习]]

策略梯度（policy gradient）方法不是先学价值再贪心地行动，而是直接沿着让期望回报增大的方向调整参数化策略 $\pi_\theta$。本篇介绍优化目标、精确梯度、带基线的 REINFORCE，以及通过学习价值估计来降低方差的 actor-critic 方法。价值函数与优势的定义见 [[rl-mdp-and-bellman-equations_zh#3. 价值函数与优势|I.A.01 价值函数与优势]]；用这些方法微调语言模型见 [[llm-rl-fine-tuning-with-ppo_zh|I.E.01 用 PPO 对 LLM 做强化学习微调]]。

## 1. 折扣目标与平均奖励目标

对于固定的起始分布 $\rho_0$：

$$
J(\theta)=\mathbb E_{S_0\sim\rho_0}[V^{\pi_\theta}(S_0)]
=\mathbb E_{\pi_\theta}\left[\sum_{t\ge0}\gamma^tR_{t+1}\right].
$$

这是按起始分布加权的折扣价值，不一定是平稳的平均奖励。在适当的遍历性假设下，另一种平均奖励目标是

$$
\bar r_\pi=\sum_s d_\pi(s)r_\pi(s)
=\lim_{T\to\infty}\frac1T\mathbb E_\pi\left[\sum_{t=0}^{T-1}R_{t+1}\right].
$$

平均奖励下的策略梯度结论使用差分价值函数（differential value function）；不要悄悄换成折扣的 $Q^\pi$。

## 2. 占用测度与精确梯度

设**未归一化**的折扣占用测度（occupancy）为

$$
\eta_\pi(s)=\sum_{t\ge0}\gamma^t\Pr_\pi(S_t=s\mid S_0\sim\rho_0).
$$

则

$$
\nabla_\theta J=\sum_s\eta_\pi(s)\sum_a\nabla_\theta\pi_\theta(a\mid s)Q^\pi(s,a).
$$

对于 $d_\pi^\gamma=(1-\gamma)\eta_\pi$ 且 $\gamma<1$：

$$
\nabla_\theta J=\frac1{1-\gamma}\mathbb E_{S\sim d_\pi^\gamma,A\sim\pi}
[\nabla_\theta\log\pi_\theta(A\mid S)Q^\pi(S,A)].
$$

策略梯度定理已经考虑了占用测度对 $\theta$ 的依赖；它并不会因为式中没有显式的 $\nabla d_\pi$ 项就变成近似。若使用归一化的目标，常数会改变。用别的权重对状态采样，可能改变目标或估计量。

## 3. REINFORCE 与对数导数技巧

当 $\pi_\theta(a\mid s)>0$ 时，

$$
\nabla\log\pi_\theta(a\mid s)=\frac{\nabla\pi_\theta(a\mid s)}{\pi_\theta(a\mid s)}.
$$

对于折扣的起始状态目标，基于完整回合的估计量为

$$
\hat g=\sum_{t=0}^{T-1}\gamma^t\nabla_\theta\log\pi_\theta(A_t\mid S_t)[G_t-b(S_t)],
\qquad \theta\leftarrow\theta+\alpha\hat g.
$$

所有项都要在更新之前、用采样（rollout）时的策略参数计算。只依赖状态的基线不改变得分函数梯度的期望；合适的基线可以降低方差，但任意基线不一定能做到。在 actor 更新中，把基线和优势当作固定值。

正优势会在局部鼓励被采样的动作，负优势则抑制它。这并不保证有限步长下的效果，不保证总体奖励提高，也不保证参数共享时其他状态上的概率如何变化。

## 4. Actor-critic

**actor** 是策略；**critic** 估计价值。

```mermaid
flowchart LR
    Actor["Actor：策略"] -->|"动作"| Env["环境"]
    Env -->|"奖励、下一个状态"| Critic["Critic：价值估计"]
    Critic -->|"TD 误差"| Actor
```

Q-critic 可以使用 Sarsa 式的半梯度更新：

$$
\delta_t^Q=R_{t+1}+\gamma Q_w(S_{t+1},A_{t+1})-Q_w(S_t,A_t),
\qquad w\leftarrow w+\alpha_w\delta_t^Q\nabla_wQ_w(S_t,A_t).
$$

对于状态价值 critic，定义

$$
A^\pi(s,a)=Q^\pi(s,a)-V^\pi(s),\qquad
\delta_t=R_{t+1}+\gamma V_w(S_{t+1})-V_w(S_t).
$$

$\delta_t$ 是**优势的样本估计**，不是优势的定义。若使用真实的 $V^\pi$，它在给定 $(s,a)$ 下的条件期望等于 $A^\pi(s,a)$。近似的 critic 会引入估计误差。

基本的 actor 更新与 $\delta_t\nabla_\theta\log\pi_\theta(A_t\mid S_t)$ 成正比，而 critic 使用 $w\leftarrow w+\alpha_w\delta_t\nabla_wV_w(S_t)$。要加上所选目标所要求的折扣时间权重或占用权重。终止状态的自举值为零。

## 5. 异策略 actor-critic

对于行为策略 $\mu$，动作比率 $\rho_t=\pi_\theta(A_t\mid S_t)/\mu(A_t\mid S_t)$ 在行为策略覆盖目标策略支撑集的前提下，可以修正**条件动作分布**。它本身不能修正行为策略与目标策略之间**状态分布**的不匹配。要得到目标函数的无偏梯度，可能需要对轨迹或状态分布做修正，或者换一个目标；异策略的 critic 学习也需要合适的算法。

## 6. 共享网络还是分离网络

actor 和 critic 可以共享主干网络，也可以使用各自的网络。共享参数可能导致梯度干扰，但灾难性遗忘并非不可避免。分离的模型更占内存；共享的模型仍然可以为不同的头使用不同的学习率、不同的损失权重或交替更新。[Phasic Policy Gradient](https://arxiv.org/abs/2009.04416) 是把策略训练和价值训练分阶段进行的一种方法，而不是“共享一定失败”的证明。
