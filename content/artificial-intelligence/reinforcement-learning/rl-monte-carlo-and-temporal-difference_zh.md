---
title: "I-A-03 蒙特卡洛与时序差分"
unlisted: true
permalink: ai/reinforcement_learning/rl_monte_carlo_and_temporal_difference_zh
---

[[rl-monte-carlo-and-temporal-difference_en|I-A-03 English]] · [[artificial-intelligence/reinforcement-learning/index|I-A 强化学习]]

无模型（model-free）方法从经验而不是从模型中估计价值。蒙特卡洛（Monte Carlo，MC）要等到完整回报出来；时序差分（temporal-difference，TD）学习则用自己当前的估计做自举（bootstrap）。本篇介绍这两种方法，说明每个更新如何从贝尔曼方程推出，再介绍从 Sarsa 到 Q-learning 的一族动作价值更新，以及深度 Q 学习（DQN）。这些方法所近似的贝尔曼方程见 [[rl-mdp-and-bellman-equations_zh#4. 贝尔曼期望方程|I-A-01 贝尔曼期望方程]]。

## 1. 蒙特卡洛估计

蒙特卡洛不需要状态转移模型，而是用完整回合的回报来估计价值。只用每个回合初始状态的估计器（例如教学示例“MC Basic”）是可行的，但刻意低效；它不是 MC 的一般定义。

| 选择 | 含义 |
|---|---|
| 首次访问 MC（first-visit） | 只用一个回合中每个状态或状态-动作对第一次出现时的回报更新 |
| 每次访问 MC（every-visit） | 每次出现都用来更新 |
| 探索性起点（exploring starts） | 让每个相关的起始状态-动作对都有非零概率 |
| ε-软性控制（epsilon-soft） | 在改进策略的同时保持对动作的探索 |

首次访问**不是**指只用回合的第一步。探索性起点是一种探索假设，与首次访问还是每次访问的估计方式无关；它并不意味着要用每次访问 MC。

第 $n$ 次访问时按样本平均更新：

$$
Q(s,a)\leftarrow Q(s,a)+\frac1n[G_t-Q(s,a)].
$$

这就是改写后的累计平均。按定义 $Q^\pi(s,a)=\mathbb E_\pi[G_t\mid S_t=s,A_t=a]$，所以来自独立回合的回报的平均值可以估计它；由大数定律，随着回报数增加，平均值收敛到它。把第 $n$ 个回报 $G_n$ 加进前 $n-1$ 个回报的平均值 $Q_{n-1}$，就得到增量形式：

$$
Q_n=\frac1n\sum_{i=1}^nG_i=\frac1n\big[(n-1)Q_{n-1}+G_n\big]=Q_{n-1}+\frac1n(G_n-Q_{n-1}).
$$

也有固定步长的更新。把步长设为 1，就是用最新的回报覆盖原估计；这不是 MC 的定义性规则。

## 2. 蒙特卡洛控制中的探索

对于有限动作集合，并选定一个贪心动作 $a^*$，ε-软性策略为

$$
\pi(a\mid s)=\frac{\epsilon}{|\mathcal A(s)|}+(1-\epsilon)\mathbf1[a=a^*].
$$

探索无法到达不可达的状态。覆盖性和收敛性需要关于可达性、访问频率、步长和策略更新的假设。固定的正数 $\epsilon$ 能保持探索，但不会收敛到完全贪心的策略；GLIE（greedy in the limit with infinite exploration）调度的目标是无限次探索，同时在极限下变为贪心。

## 3. 时序差分预测

TD 预测学习的是**价值函数**，而不是直接学习策略。它用当前估计做自举：

$$
\delta_t=R_{t+1}+\gamma V(S_{t+1})-V(S_t),\qquad
V(S_t)\leftarrow V(S_t)+\alpha_t\delta_t.
$$

### 3.1 TD 更新从何而来

TD 预测是对贝尔曼不动点的随机逼近：它把贝尔曼期望方程当作求根问题，用带噪声的样本来求解。

**把方程写成求根。** $V^\pi$ 是在每个状态上贝尔曼残差都为零的价值函数：

$$
g(V)(s)=\mathbb E_\pi[R_{t+1}+\gamma V(S_{t+1})\mid S_t=s]-V(s)=0.
$$

用算子记号，残差就是 $(T_\pi V)(s)-V(s)$，其中期望以 $S_t=s$ 且动作遵循 $\pi$ 为条件。

**Robbins–Monro 方法。** 要求 $g(\theta)=0$ 的根，而手头只有满足 $\mathbb E[\tilde g(\theta)]=g(\theta)$ 的带噪观测 $\tilde g(\theta)$ 时，迭代

$$
\theta_{k+1}=\theta_k+\alpha_k\tilde g(\theta_k).
$$

这里状态 $s$ 上的残差随 $V(s)$ 增大而减小（$\gamma<1$ 时 $-V(s)$ 项占主导）。因此价值高于根时，残差平均为负，这一步把它调低；低于根时则调高。

**用一个样本代替期望。** 没有模型就算不出期望，但观测到的一次转移 $(S_t,R_{t+1},S_{t+1})$ 对当前的 $V$ 给出了 $S_t$ 处残差的一个无偏样本：

$$
\tilde g(V)(S_t)=R_{t+1}+\gamma V(S_{t+1})-V(S_t)=\delta_t.
$$

把这个样本代入 Robbins–Monro 的迭代，正好得到 TD 更新 $V(S_t)\leftarrow V(S_t)+\alpha_t\delta_t$。其中的采样部分 $R_{t+1}+\gamma V(S_{t+1})$ 称为 **TD 目标**：一个真实奖励，加上对剩余回报的当前估计。蒙特卡洛对方程 $V^\pi(s)=\mathbb E_\pi[G_t\mid S_t=s]$ 采用同样的模式，样本是 $G_t-V(S_t)$：不需要自举，但必须等到回合结束。

### 3.2 收敛需要什么

推导给出的是更新的形式，而不是收敛的保证。一个带加号的更新本身并不保证收敛，正如它对任意求根问题也不保证一样：期望更新必须稳定，采样和步长假设也必须成立。

常见的表格型条件包括充分的访问，以及每个状态的步长满足 $\sum_t\alpha_t=\infty$ 和 $\sum_t\alpha_t^2<\infty$。这就是 Robbins–Monro 条件：步长总和足够大，才能从任何起点到达根；步长又足够小，噪声才能被平均掉。$\alpha_t=1/t$ 同时满足这两个条件。奖励样本本身可能有噪声；TD 目标并不总是比现有估计噪声更小，也不是每一次更新都更准确。

## 4. 同一条更新规则，五种目标

各种动作价值方法共用一条更新规则，只是目标 $y_t$ 不同：

$$
Q(S_t,A_t)\leftarrow Q(S_t,A_t)+\alpha_t[y_t-Q(S_t,A_t)].
$$

| 算法 | 目标 $y_t$ | 所采样的方程 | 限定条件 |
|---|---|---|---|
| Sarsa | $R_{t+1}+\gamma Q(S_{t+1},A_{t+1})$ | $Q^\pi$ 的贝尔曼期望方程 | 当下一个动作遵循行为/目标策略时是同策略（on-policy） |
| Q-learning | $R_{t+1}+\gamma\max_aQ(S_{t+1},a)$ | $Q^*$ 的贝尔曼最优方程 | 异策略（off-policy）的最优回溯 |
| Expected Sarsa | $R_{t+1}+\gamma\sum_a\pi(a\mid S_{t+1})Q(S_{t+1},a)$ | $Q^\pi$ 的贝尔曼期望方程，下一个动作精确求平均 | 可以是同策略也可以是异策略，取决于期望中使用的策略 |
| $n$ 步 Sarsa | $\sum_{k=0}^{n-1}\gamma^kR_{t+k+1}+\gamma^nQ(S_{t+n},A_{t+n})$ | $Q^\pi$ 的 $n$ 步贝尔曼期望方程 | 在终止处截断，终止状态不做自举 |
| 蒙特卡洛 | $G_t$ | $Q^\pi$ 作为期望回报的定义 | 不自举；等待完整回报 |

在给定下一个状态的条件下，Expected Sarsa 消除了对下一个动作采样带来的方差；它不能消除状态转移和奖励的不确定性。这些更新看起来像是对目标做回归，但在函数逼近下的自举更新通常是**半梯度**（semi-gradient），而不是均方贝尔曼残差的完整梯度。

### 4.1 各个目标从何而来

每个目标都是 [[rl-mdp-and-bellman-equations_zh#4.1 方程如何从定义推出|I-A-01 推导]] 中某个贝尔曼方程右边的一个样本。写成一步的期望，$Q^\pi$ 的方程为

$$
Q^\pi(s,a)=\mathbb E_\pi[R_{t+1}+\gamma Q^\pi(S_{t+1},A_{t+1})\mid S_t=s,A_t=a].
$$

Sarsa 用观测到的 $(R_{t+1},S_{t+1},A_{t+1})$ 代替期望。Expected Sarsa 只采样 $(R_{t+1},S_{t+1})$，对 $A_{t+1}$ 精确求平均。Q-learning 采样的是最优方程 $Q^*(s,a)=\mathbb E[R_{t+1}+\gamma\max_{a'}Q^*(S_{t+1},a')\mid S_t=s,A_t=a]$，其中不涉及下一步实际采取的动作；这就是 Q-learning 属于异策略的原因。

把方程代入自身 $n-1$ 次，得到 $n$ 步形式

$$
Q^\pi(s,a)=\mathbb E_\pi\Big[\sum_{k=0}^{n-1}\gamma^kR_{t+k+1}+\gamma^nQ^\pi(S_{t+n},A_{t+n})\,\Big|\,S_t=s,A_t=a\Big].
$$

让 $n$ 一直延伸到回合结束，就只剩下蒙特卡洛目标 $G_t$。$n$ 越大，用到的真实奖励越多、当前估计越少：来自估计的偏差更小，来自样本的方差更大。

**把更新看作一步回归。** 对固定的目标 $y_t$，损失 $\tfrac12(y_t-Q)^2$ 对 $Q$ 的导数是 $-(y_t-Q)$，所以步长为 $\alpha_t$ 的一步梯度下降，正好就是上面那条共用的更新规则。尽管目标里含有估计值，它仍被当作常数；正因如此，自举更新是半梯度更新。

## 5. 深度 Q 学习（DQN）

DQN 用网络 $Q_w(s,a)$ 代替表格。对于从经验回放缓冲区（replay buffer）取出的一个样本，使用单独的目标网络 $w^-$：

$$
y=R+\gamma(1-d)\max_{a'}Q_{w^-}(S',a'),\qquad
L(w)=\mathbb E[(Q_w(S,A)-\operatorname{stopgrad}(y))^2].
$$

这里 $d=1$ 表示真正的终止。因时间上限而截断不一定是终止；在合适的情况下，应从截断时实际的最后观测做自举。

这个损失把表格型更新搬到了网络上。保持目标 $y$ 不变，对 $\tfrac12(Q_w(S,A)-y)^2$ 做一步梯度下降：

$$
w\leftarrow w+\alpha\,[y-Q_w(S,A)]\,\nabla_wQ_w(S,A).
$$

如果 $Q_w$ 是每个 $(s,a)$ 一个参数的表格，梯度在 $(S,A)$ 这一项上为 1、其余为 0，这一步就变成第 4 节的 Q-learning 更新。目标网络在两次复制之间保持 $y$ 不变，回归目标就不会随每一步移动。

从回放缓冲区采样小批量，更新在线网络，并定期把在线网络的权重复制到目标网络。也常用 Huber 损失。经验回放和目标网络能提高稳定性，但在非线性逼近下并不能保证一般意义上收敛到 $Q^*$。参见 [DQN 论文](https://www.nature.com/articles/nature14236)。
