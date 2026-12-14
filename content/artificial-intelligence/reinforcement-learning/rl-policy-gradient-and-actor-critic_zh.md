---
title: "I-A-04 策略梯度"
unlisted: true
permalink: ai/reinforcement_learning/rl_policy_gradient_and_actor_critic_zh
---

[[rl-policy-gradient-and-actor-critic_en|I-A-04 English]] · [[artificial-intelligence/reinforcement-learning/index|I-A 强化学习]]

策略梯度（policy gradient）方法不是先学价值再贪心地行动，而是直接沿着让期望回报增大的方向调整参数化策略 $\pi_\theta$。本篇介绍优化目标、精确梯度及其如何从轨迹概率推出、带基线的 REINFORCE，以及通过学习价值估计来降低方差的 actor-critic 方法。价值函数与优势的定义见 [[rl-mdp-and-bellman-equations_zh#3. 价值函数与优势|I-A-01 价值函数与优势]]；用这些方法微调语言模型见 [[llm-rl-fine-tuning-with-ppo_zh|I-B-08 用 PPO 对 LLM 做强化学习微调]]。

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

### 3.1 从目标函数到估计量

把目标写成对轨迹 $\tau=(S_0,A_0,R_1,\ldots,S_T)$ 的期望，轨迹的概率为

$$
P_\theta(\tau)=\rho_0(S_0)\prod_{t=0}^{T-1}\pi_\theta(A_t\mid S_t)\,p(S_{t+1},R_{t+1}\mid S_t,A_t),
\qquad J(\theta)=\sum_\tau P_\theta(\tau)R(\tau),
$$

其中 $R(\tau)=\sum_{t=0}^{T-1}\gamma^tR_{t+1}$。

**把梯度移到概率上。** 一条固定轨迹的奖励与 $\theta$ 无关。对 $P_\theta(\tau)$ 使用对数导数技巧，和式又变回期望，可以用采样的回合来估计：

$$
\nabla_\theta J=\sum_\tau\nabla_\theta P_\theta(\tau)R(\tau)
=\sum_\tau P_\theta(\tau)\nabla_\theta\log P_\theta(\tau)R(\tau)
=\mathbb E_\tau[\nabla_\theta\log P_\theta(\tau)R(\tau)].
$$

**只有策略依赖 $\theta$。** 取对数把乘积变成求和，起始分布和环境动态在求梯度时消失，因此不需要环境模型：

$$
\nabla_\theta\log P_\theta(\tau)=\sum_{t=0}^{T-1}\nabla_\theta\log\pi_\theta(A_t\mid S_t).
$$

**动作改变不了之前的奖励。** 在抽取 $A_t$ 时，之前得到的奖励已经确定，而 $\mathbb E_{A\sim\pi_\theta(\cdot\mid s)}[\nabla_\theta\log\pi_\theta(A\mid s)]=0$（第 3.2 节），所以这些奖励与 $\nabla_\theta\log\pi_\theta(A_t\mid S_t)$ 的乘积平均为零。只剩下从时刻 $t$ 起的奖励，$\sum_{k\ge t}\gamma^kR_{k+1}=\gamma^tG_t$：

$$
\nabla_\theta J=\mathbb E\Big[\sum_{t=0}^{T-1}\gamma^tG_t\,\nabla_\theta\log\pi_\theta(A_t\mid S_t)\Big].
$$

由于 $\mathbb E[G_t\mid S_t,A_t]=Q^\pi(S_t,A_t)$，这正是第 2 节的定理，只是写成对时间步求和，而不是对占用测度求和。

### 3.2 为什么基线不改变梯度

对任何只依赖状态的函数 $b(s)$，所有动作的概率之和为 1，所以它们的梯度之和为零：

$$
\mathbb E_{A\sim\pi_\theta(\cdot\mid s)}[\nabla_\theta\log\pi_\theta(A\mid s)\,b(s)]
=b(s)\sum_a\nabla_\theta\pi_\theta(a\mid s)
=b(s)\,\nabla_\theta\sum_a\pi_\theta(a\mid s)=b(s)\,\nabla_\theta1=0.
$$

因此可以把 $G_t$ 换成 $G_t-b(S_t)$，而不改变梯度的期望。取 $b=V^\pi$ 时，权重就是优势 $Q^\pi-V^\pi$ 的估计：比该状态平均水平好的动作被推高，差的被压低。与动作无关的那部分回报被减掉，这通常能降低方差。

### 3.3 REINFORCE 更新

对于折扣的起始状态目标，基于完整回合的估计量为

$$
\hat g=\sum_{t=0}^{T-1}\gamma^t\nabla_\theta\log\pi_\theta(A_t\mid S_t)[G_t-b(S_t)],
\qquad \theta\leftarrow\theta+\alpha\hat g.
$$

所有项都要在更新之前、用采样（rollout）时的策略参数计算。只依赖状态的基线不改变得分函数梯度的期望；合适的基线可以降低方差，但任意基线不一定能做到。在 actor 更新中，把基线和优势当作固定值。

把对数导数展开，可以看出一步更新如何对待被采样的动作：

$$
\theta\leftarrow\theta+\alpha\,\beta_t\,\nabla_\theta\pi_\theta(A_t\mid S_t),\qquad
\beta_t=\frac{\gamma^t[G_t-b(S_t)]}{\pi_\theta(A_t\mid S_t)}.
$$

当 $\beta_t>0$ 时，这一步沿着提高被采样动作概率的方向走；$\beta_t<0$ 时则降低它。除以 $\pi_\theta(A_t\mid S_t)$ 补偿了动作被采样的频率：常见的动作得到许多小步，罕见的动作得到少数大步，所以没有哪个动作只因为常被抽到而受到偏袒。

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

$\delta_t$ 是**优势的样本估计**，不是优势的定义。若使用真实的 $V^\pi$，它在给定 $(s,a)$ 下的条件期望等于 $A^\pi(s,a)$，因为由 [[rl-mdp-and-bellman-equations_zh#4.1 方程如何从定义推出|I-A-01 贝尔曼方程推导]] 的第 3 步，前两项的平均就是 $Q^\pi(s,a)$：

$$
\mathbb E[R_{t+1}+\gamma V^\pi(S_{t+1})\mid S_t=s,A_t=a]-V^\pi(s)=Q^\pi(s,a)-V^\pi(s)=A^\pi(s,a).
$$

因此 actor 可以用 critic 的一步 TD 误差代替第 3.2 节的 $G_t-b(S_t)$：优势权重相同，但走一步就能得到，不必等到回合结束。近似的 critic 会引入估计误差。

基本的 actor 更新与 $\delta_t\nabla_\theta\log\pi_\theta(A_t\mid S_t)$ 成正比，而 critic 使用 $w\leftarrow w+\alpha_w\delta_t\nabla_wV_w(S_t)$。要加上所选目标所要求的折扣时间权重或占用权重。终止状态的自举值为零。

## 5. 异策略 actor-critic

对于行为策略 $\mu$，动作比率 $\rho_t=\pi_\theta(A_t\mid S_t)/\mu(A_t\mid S_t)$ 在行为策略覆盖目标策略支撑集的前提下，可以修正**条件动作分布**。这就是重要性采样：如果凡是 $\pi_\theta(a\mid s)>0$ 的地方都有 $\mu(a\mid s)>0$，那么对动作的任意函数 $f$，

$$
\mathbb E_{A\sim\pi_\theta(\cdot\mid s)}[f(A)]=\sum_a\mu(a\mid s)\frac{\pi_\theta(a\mid s)}{\mu(a\mid s)}f(a)=\mathbb E_{A\sim\mu(\cdot\mid s)}[\rho\,f(A)].
$$

取 $f=\delta\,\nabla_\theta\log\pi_\theta$，加权后的 actor 更新为 $\rho_t\delta_t\nabla_\theta\log\pi_\theta(A_t\mid S_t)=\delta_t\nabla_\theta\pi_\theta(A_t\mid S_t)/\mu(A_t\mid S_t)$。

这个比率本身不能修正行为策略与目标策略之间**状态分布**的不匹配。要得到目标函数的无偏梯度，可能需要对轨迹或状态分布做修正，或者换一个目标；异策略的 critic 学习也需要合适的算法。

## 6. 共享网络还是分离网络

actor 和 critic 可以共享主干网络，也可以使用各自的网络。共享参数可能导致梯度干扰，但灾难性遗忘并非不可避免。分离的模型更占内存；共享的模型仍然可以为不同的头使用不同的学习率、不同的损失权重或交替更新。[Phasic Policy Gradient](https://arxiv.org/abs/2009.04416) 是把策略训练和价值训练分阶段进行的一种方法，而不是“共享一定失败”的证明。
