---
title: "I.A.01 马尔可夫决策过程与贝尔曼方程"
unlisted: true
permalink: ai/reinforcement_learning/rl_mdp_and_bellman_equations_zh
---

[[rl-mdp-and-bellman-equations_en|I.A.01 English]] · [[artificial-intelligence/reinforcement-learning/planning/index|I.A.00 基于模型的规划]] · [[artificial-intelligence/reinforcement-learning/index|I.A–B.– 强化学习]]

强化学习研究这样一个智能体（agent）：它观察状态、选择动作并获得奖励。本篇定义马尔可夫决策过程（Markov decision process，MDP）、回报、价值函数，以及后续方法要求解或近似的贝尔曼方程（Bellman equation）。为便于阅读，公式使用离散的状态和动作；在连续情形中，求和换成积分。已知模型时如何求解这些方程见 [[rl-dynamic-programming_zh|I.A.02 动态规划]]，如何从经验中学习见 [[rl-monte-carlo-and-temporal-difference_zh|I.B.01 蒙特卡洛与时序差分学习]]。

## 1. 马尔可夫决策过程

在时刻 $t$，智能体观察状态 $S_t$，选择动作 $A_t$，然后得到奖励 $R_{t+1}$ 和下一个状态 $S_{t+1}$。

| 符号 | 含义 |
|---|---|
| $\mathcal S$ | 状态空间；$s$ 是其中一个状态，不是整个集合 |
| $\mathcal A(s)$ | 状态 $s$ 下可选的动作 |
| $p(s',r\mid s,a)$ | 下一个状态与奖励的联合分布 |
| $\pi(a\mid s)$ | 随机策略；确定性策略只选一个动作 |
| $\rho_0$ | 初始状态分布 |
| $\gamma$ | 折扣因子 |

状态必须包含足够的信息，使马尔可夫假设成立：

$$
p(S_{t+1},R_{t+1}\mid S_0,A_0,\ldots,S_t,A_t)
=p(S_{t+1},R_{t+1}\mid S_t,A_t).
$$

单独的状态转移概率和奖励概率是这个联合分布的边缘分布，两者不一定相互独立。部分观测不一定是马尔可夫状态。

## 2. 回合与回报

一个有限回合（episode）包含 $T$ 个动作，轨迹为 $(S_0,A_0,R_1,\ldots,S_{T-1},A_{T-1},R_T,S_T)$。从时刻 $t$ 起的回报为

$$
G_t=\sum_{k=0}^{T-t-1}\gamma^kR_{t+k+1}.
$$

对于持续性任务，这个和可能是无穷大。奖励有界且 $0\le\gamma<1$ 时，折扣回报是有限的。不打折扣的回合式问题需要合适的终止条件或可积性假设。

## 3. 价值函数与优势

价值是**以起始状态（和动作）以及之后所遵循的策略为条件**的期望：

$$
V^\pi(s)=\mathbb E_\pi[G_t\mid S_t=s],\qquad
Q^\pi(s,a)=\mathbb E_\pi[G_t\mid S_t=s,A_t=a].
$$

$V^\pi(s)$ 是从某个状态出发的期望回报；$Q^\pi(s,a)$ 还额外以第一个动作为条件。**优势**（advantage）

$$
A^\pi(s,a)=Q^\pi(s,a)-V^\pi(s)
$$

衡量动作 $a$ 比该状态下策略的平均动作好多少。

## 4. 贝尔曼期望方程

$$
V^\pi(s)=\sum_a\pi(a\mid s)Q^\pi(s,a)
=\sum_a\pi(a\mid s)\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^\pi(s')],
$$

$$
Q^\pi(s,a)=\sum_{s',r}p(s',r\mid s,a)
\left[r+\gamma\sum_{a'}\pi(a'\mid s')Q^\pi(s',a')\right].
$$

终止状态的价值设为零。

## 5. 贝尔曼最优方程

最优方程把“按策略对下一个动作求平均”换成“取最大值”：

$$
V^*(s)=\max_a\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^*(s')],
$$

$$
Q^*(s,a)=\sum_{s',r}p(s',r\mid s,a)[r+\gamma\max_{a'}Q^*(s',a')].
$$
