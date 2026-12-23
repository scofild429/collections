---
title: "I-A-04 策略梯度"
unlisted: true
permalink: ai/reinforcement_learning/rl_policy_gradient_and_actor_critic_zh
---

[[rl-policy-gradient-and-actor-critic_en|I-A-04 English]] · [[artificial-intelligence/reinforcement-learning/index|I-A 强化学习]]

前面的方法都是先学价值，再挑看起来最好的动作。**策略梯度**（policy gradient）方法跳过这一步。策略 $\pi_\theta$ 是一个带可调数字 $\theta$ 的函数（比如一个神经网络），这些方法直接朝着让期望回报变大的方向调这些数字。

这一篇依次讲：到底在最大化什么；精确的梯度是什么，又怎样从整条运行的概率推出来；带基线的 REINFORCE 方法；最后是 **actor-critic** 方法，它还会学一个价值估计，让更新的噪声更小。价值函数和优势的定义见 [[rl-mdp-and-bellman-equations_zh#3. 价值函数与优势|I-A-01 价值函数与优势]]。用这些方法微调语言模型，见 [[llm-rl-fine-tuning-with-ppo_zh|I-B-08 用 PPO 对 LLM 做强化学习微调]]。

## 1. 折扣目标与平均奖励目标

通常的目标是期望的折扣回报，对起始状态取平均。对于固定的起始分布 $\rho_0$：

$$
J(\theta)=\mathbb E_{S_0\sim\rho_0}[V^{\pi_\theta}(S_0)]
=\mathbb E_{\pi_\theta}\left[\sum_{t\ge0}\gamma^tR_{t+1}\right].
$$

这是按起始状态加权的折扣价值。它不一定是长期下来每一步的平均奖励。对于永不结束的任务，那个长期平均是另一个目标。假设这个过程最终会稳定下来，按固定的比例访问各个状态（**遍历性**假设，ergodicity），这个长期平均就是

$$
\bar r_\pi=\sum_s d_\pi(s)r_\pi(s)
=\lim_{T\to\infty}\frac1T\mathbb E_\pi\left[\sum_{t=0}^{T-1}R_{t+1}\right].
$$

平均奖励目标的策略梯度结论，用的是它自己的一种价值（差分价值函数，differential value function）。不要悄悄换成折扣的 $Q^\pi$。

## 2. 占用测度与精确梯度

**占用测度**（occupancy）数的是策略访问每个状态有多频繁，越晚的访问打的折扣越多。**不归一化**（不缩放到加起来等于一）时，它是

$$
\eta_\pi(s)=\sum_{t\ge0}\gamma^t\Pr_\pi(S_t=s\mid S_0\sim\rho_0).
$$

于是

$$
\nabla_\theta J=\sum_s\eta_\pi(s)\sum_a\nabla_\theta\pi_\theta(a\mid s)Q^\pi(s,a).
$$

对于 $d_\pi^\gamma=(1-\gamma)\eta_\pi$ 且 $\gamma<1$：

$$
\nabla_\theta J=\frac1{1-\gamma}\mathbb E_{S\sim d_\pi^\gamma,A\sim\pi}
[\nabla_\theta\log\pi_\theta(A\mid S)Q^\pi(S,A)].
$$

这就是 **策略梯度定理**（policy-gradient theorem）。改变 $\theta$ 也会改变哪些状态被访问，而定理已经把这一点考虑进去了。它并不会因为式子里没出现 $\nabla d_\pi$ 项就成了近似。如果用归一化的目标，前面的常数会变。用别的权重去抽样状态，可能会改变目标或估计。

## 3. REINFORCE 与对数导数技巧

关键工具是 **对数导数技巧**（log-derivative trick）。当 $\pi_\theta(a\mid s)>0$ 时，由链式法则得到

$$
\nabla\log\pi_\theta(a\mid s)=\frac{\nabla\pi_\theta(a\mid s)}{\pi_\theta(a\mid s)}.
$$

### 3.1 从目标函数到估计量

把目标写成对整条运行（**轨迹**，trajectory）$\tau=(S_0,A_0,R_1,\ldots,S_T)$ 的平均，每条轨迹的概率是

$$
P_\theta(\tau)=\rho_0(S_0)\prod_{t=0}^{T-1}\pi_\theta(A_t\mid S_t)\,p(S_{t+1},R_{t+1}\mid S_t,A_t),
\qquad J(\theta)=\sum_\tau P_\theta(\tau)R(\tau),
$$

其中 $R(\tau)=\sum_{t=0}^{T-1}\gamma^tR_{t+1}$。

**第 1 步：把梯度移到概率上。** 一条给定轨迹的奖励和 $\theta$ 无关；只有这条轨迹出现的可能性和它有关。对 $P_\theta(\tau)$ 用对数导数技巧，求和就又变回了平均，你可以用抽样得到的回合来估计它：

$$
\nabla_\theta J=\sum_\tau\nabla_\theta P_\theta(\tau)R(\tau)
=\sum_\tau P_\theta(\tau)\nabla_\theta\log P_\theta(\tau)R(\tau)
=\mathbb E_\tau[\nabla_\theta\log P_\theta(\tau)R(\tau)].
$$

**第 2 步：只有策略依赖 $\theta$。** 取对数把乘积变成求和。起始分布和世界自己的行为（它的动态）都和 $\theta$ 无关，所以它们在梯度里消失了。这意味着你不需要世界的模型：

$$
\nabla_\theta\log P_\theta(\tau)=\sum_{t=0}^{T-1}\nabla_\theta\log\pi_\theta(A_t\mid S_t).
$$

**第 3 步：一个动作改变不了之前的奖励。** 选 $A_t$ 的时候，它之前的奖励已经定了。而且 $\mathbb E_{A\sim\pi_\theta(\cdot\mid s)}[\nabla_\theta\log\pi_\theta(A\mid s)]=0$（第 3.2 节）。所以这些之前的奖励乘上 $\nabla_\theta\log\pi_\theta(A_t\mid S_t)$，平均下来是零。只剩下从时刻 $t$ 起的奖励，$\sum_{k\ge t}\gamma^kR_{k+1}=\gamma^tG_t$：

$$
\nabla_\theta J=\mathbb E\Big[\sum_{t=0}^{T-1}\gamma^tG_t\,\nabla_\theta\log\pi_\theta(A_t\mid S_t)\Big].
$$

由于 $\mathbb E[G_t\mid S_t,A_t]=Q^\pi(S_t,A_t)$，这和第 2 节是同一个定理，只是写成对时间步求和，而不是对占用测度求和。

### 3.2 为什么基线不改变梯度

**基线**（baseline）$b(s)$ 是任何只取决于状态的数，比如从那里出发的平均回报。所有动作的概率加起来总是 1，所以它们的梯度加起来是零：

$$
\mathbb E_{A\sim\pi_\theta(\cdot\mid s)}[\nabla_\theta\log\pi_\theta(A\mid s)\,b(s)]
=b(s)\sum_a\nabla_\theta\pi_\theta(a\mid s)
=b(s)\,\nabla_\theta\sum_a\pi_\theta(a\mid s)=b(s)\,\nabla_\theta1=0.
$$

所以你可以把 $G_t$ 换成 $G_t-b(S_t)$，梯度平均来说保持不变。取 $b=V^\pi$ 时，权重估计的就是优势 $Q^\pi-V^\pi$：在那个状态下比平常做得好的动作被推高，差的被压低。把回报中和动作无关的那部分减掉，往往能让估计的噪声小很多。

### 3.3 REINFORCE 更新

合起来，用一个完整回合得到的估计和更新是：

$$
\hat g=\sum_{t=0}^{T-1}\gamma^t\nabla_\theta\log\pi_\theta(A_t\mid S_t)[G_t-b(S_t)],
\qquad \theta\leftarrow\theta+\alpha\hat g.
$$

每一项都要在改动任何东西之前、用玩这个回合的那个策略来算。只取决于状态的基线永远不会改变梯度的期望。选得好的基线能让噪声更小，但随便选一个不一定有帮助。更新策略时，把基线和优势当作固定的。

把对数导数展开，可以看出一步更新对被选中的动作做了什么：

$$
\theta\leftarrow\theta+\alpha\,\beta_t\,\nabla_\theta\pi_\theta(A_t\mid S_t),\qquad
\beta_t=\frac{\gamma^t[G_t-b(S_t)]}{\pi_\theta(A_t\mid S_t)}.
$$

当 $\beta_t>0$ 时，这一步让这个动作更可能被选；$\beta_t<0$ 时则更不可能。除以 $\pi_\theta(A_t\mid S_t)$，补偿了每个动作被选中的频率。常见的动作得到很多次小推动，罕见的动作得到几次大推动，所以没有哪个动作只因为常被选中就占便宜。

所以正的优势会把这个动作往上推一点，负的往下推一点，至少在步子足够小时是这样。但对于更大的步子、总奖励是否上升、共用同一组参数的其他状态会怎样，这些都没有保证。

## 4. Actor-critic

REINFORCE 得等到回合结束，而且它的估计噪声很大。actor-critic 方法加了第二个学习者。**actor** 是策略，负责选动作。**critic** 估计价值，每走一步就告诉 actor，情况比预期的好还是差。

```mermaid
flowchart LR
    Actor["Actor：策略"] -->|"动作"| Env["环境"]
    Env -->|"奖励、下一个状态"| Critic["Critic：价值估计"]
    Critic -->|"TD 误差"| Actor
```

学习 $Q$ 的 critic 可以用 Sarsa 式的半梯度更新：

$$
\delta_t^Q=R_{t+1}+\gamma Q_w(S_{t+1},A_{t+1})-Q_w(S_t,A_t),
\qquad w\leftarrow w+\alpha_w\delta_t^Q\nabla_wQ_w(S_t,A_t).
$$

对于学习状态价值 $V$ 的 critic，定义

$$
A^\pi(s,a)=Q^\pi(s,a)-V^\pi(s),\qquad
\delta_t=R_{t+1}+\gamma V_w(S_{t+1})-V_w(S_t).
$$

$\delta_t$ 是 **从一个样本得到的优势估计**，不是优势的定义。用真实的 $V^\pi$ 时，它在给定 $(s,a)$ 下的平均等于 $A^\pi(s,a)$，因为根据 [[rl-mdp-and-bellman-equations_zh#4.1 方程如何从定义推出|I-A-01 贝尔曼方程推导]] 的第 3 步，前两项的平均就是 $Q^\pi(s,a)$：

$$
\mathbb E[R_{t+1}+\gamma V^\pi(S_{t+1})\mid S_t=s,A_t=a]-V^\pi(s)=Q^\pi(s,a)-V^\pi(s)=A^\pi(s,a).
$$

所以 actor 可以用 critic 的一步 TD 误差，代替第 3.2 节的 $G_t-b(S_t)$。这是同样的优势权重，但走一步就能拿到，不用等回合结束。不过 critic 只是大致准确，会带来一些误差。

基本的 actor 更新和 $\delta_t\nabla_\theta\log\pi_\theta(A_t\mid S_t)$ 成正比，critic 则用 $w\leftarrow w+\alpha_w\delta_t\nabla_wV_w(S_t)$ 更新。如果你所选的目标需要时间折扣或占用权重，也要加上。回合结束后的价值为零。

## 5. 异策略 actor-critic

有时数据来自另一个策略，也就是 **行为策略**（behavior policy）$\mu$，而不是你正在训练的那个。比率 $\rho_t=\pi_\theta(A_t\mid S_t)/\mu(A_t\mid S_t)$ 可以修正 **在给定状态下选了哪些动作**，前提是 $\mu$ 会去试目标策略可能采取的每一个动作。这就是 **重要性采样**（importance sampling）：如果凡是 $\pi_\theta(a\mid s)>0$ 的地方都有 $\mu(a\mid s)>0$，那么对动作的任意函数 $f$，

$$
\mathbb E_{A\sim\pi_\theta(\cdot\mid s)}[f(A)]=\sum_a\mu(a\mid s)\frac{\pi_\theta(a\mid s)}{\mu(a\mid s)}f(a)=\mathbb E_{A\sim\mu(\cdot\mid s)}[\rho\,f(A)].
$$

取 $f=\delta\,\nabla_\theta\log\pi_\theta$，加权后的 actor 一步是 $\rho_t\delta_t\nabla_\theta\log\pi_\theta(A_t\mid S_t)=\delta_t\nabla_\theta\pi_\theta(A_t\mid S_t)/\mu(A_t\mid S_t)$。

光靠这个比率，修正不了两个策略 **访问的状态不一样** 这件事。要得到对目标策略平均来说正确的梯度，可能需要对整条轨迹或对状态做修正，或者换一个目标。用别人的数据训练 critic，也需要合适的方法。

## 6. 共享网络还是分离网络

actor 和 critic 可以共用一个网络（一个共享主干、两个输出），也可以各用各的。共用时，两个训练目标可能把共享的数字往不同的方向拉（梯度干扰）。但这不一定意味着一方会把另一方学到的东西全抹掉。分开的网络更占内存。共用的网络仍然可以给每个输出不同的学习率、给两个损失不同的权重，或者轮流训练它们。[Phasic Policy Gradient](https://arxiv.org/abs/2009.04416) 是把策略训练和价值训练分成不同阶段的一种方法。它并不能证明共用一定会失败。
