---
title: "I-A-01 MDP 与贝尔曼方程"
unlisted: true
permalink: ai/reinforcement_learning/rl_mdp_and_bellman_equations_zh
---

[[rl-mdp-and-bellman-equations_en|I-A-01 English]] · [[artificial-intelligence/reinforcement-learning/index|I-A 强化学习]]

强化学习研究这样一个智能体（agent）：它观察状态、选择动作并获得奖励。本篇定义马尔可夫决策过程（Markov decision process，MDP）、回报、价值函数，以及后续方法要求解或近似的贝尔曼方程（Bellman equation），并说明每个方程如何从定义推出。为便于阅读，公式使用离散的状态和动作；在连续情形中，求和换成积分。已知模型时如何求解这些方程见 [[rl-dynamic-programming_zh|I-A-02 动态规划]]，如何从经验中学习见 [[rl-monte-carlo-and-temporal-difference_zh|I-A-03 蒙特卡洛与时序差分学习]]。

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

把第一个奖励从和式中提出来，就得到所有贝尔曼方程所依赖的递推关系：

$$
G_t=R_{t+1}+\gamma\sum_{k=0}^{T-t-2}\gamma^kR_{t+k+2}=R_{t+1}+\gamma G_{t+1}.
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

### 4.1 方程如何从定义推出

从 $V^\pi$ 的定义和 [[#2. 回合与回报|I-A-01 回合与回报]] 中的递推 $G_t=R_{t+1}+\gamma G_{t+1}$ 出发：

$$
V^\pi(s)=\mathbb E_\pi[R_{t+1}+\gamma G_{t+1}\mid S_t=s].
$$

**第 1 步：对第一个动作求平均。** 由全期望公式，按 $A_t=a$ 拆开，策略以概率 $\pi(a\mid s)$ 选择该动作。剩下的条件期望按定义就是 $Q^\pi(s,a)$：

$$
V^\pi(s)=\sum_a\pi(a\mid s)\,\underbrace{\mathbb E_\pi[R_{t+1}+\gamma G_{t+1}\mid S_t=s,A_t=a]}_{Q^\pi(s,a)}.
$$

**第 2 步：对环境的反馈求平均。** 给定 $(s,a)$，下一个状态与奖励 $(s',r)$ 以概率 $p(s',r\mid s,a)$ 出现：

$$
Q^\pi(s,a)=\sum_{s',r}p(s',r\mid s,a)\Big[r+\gamma\,\mathbb E_\pi[G_{t+1}\mid S_t=s,A_t=a,R_{t+1}=r,S_{t+1}=s']\Big].
$$

**第 3 步：利用马尔可夫性。** $S_{t+1}=s'$ 之后发生的事只取决于 $s'$ 和同一个策略，所以内层期望就是 $V^\pi(s')$：

$$
Q^\pi(s,a)=\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^\pi(s')].
$$

把第 3 步代入第 1 步，就得到 $V^\pi$ 的方程；把 $V^\pi(s')=\sum_{a'}\pi(a'\mid s')Q^\pi(s',a')$ 代入第 3 步，就得到 $Q^\pi$ 的方程。换句话说：一个状态的价值，等于走一步的期望奖励，加上这一步到达之处的折扣价值。

### 4.2 矩阵形式

对于有限 MDP，把策略的一步期望奖励和状态转移矩阵写成

$$
r_\pi(s)=\sum_a\pi(a\mid s)\sum_{s',r}p(s',r\mid s,a)\,r,\qquad
P_\pi(s,s')=\sum_a\pi(a\mid s)\sum_rp(s',r\mid s,a).
$$

于是所有状态的贝尔曼期望方程合起来是一个线性方程组：

$$
V^\pi=r_\pi+\gamma P_\pi V^\pi
\quad\Longrightarrow\quad
V^\pi=(I-\gamma P_\pi)^{-1}r_\pi.
$$

$P_\pi$ 的每一行之和为 1，所以当 $\gamma<1$ 时矩阵 $I-\gamma P_\pi$ 可逆。[[rl-dynamic-programming_zh|I-A-02 动态规划]] 使用这套记号。

## 5. 贝尔曼最优方程

最优方程把“按策略对下一个动作求平均”换成“取最大值”：

$$
V^*(s)=\max_a\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^*(s')],
$$

$$
Q^*(s,a)=\sum_{s',r}p(s',r\mid s,a)[r+\gamma\max_{a'}Q^*(s',a')].
$$

### 5.1 为什么出现最大值

最优策略使每个状态的价值都最大：$V^*(s)=\max_\pi V^\pi(s)$，$Q^*(s,a)=\max_\pi Q^\pi(s,a)$。由两点观察可以得到这两个方程。

**第一个动作之后。** [[#4.1 方程如何从定义推出|I-A-01 推导]] 的第 2、3 步与第一步之后智能体怎么做无关。从 $S_{t+1}$ 起按最优方式行动，价值为 $V^*(s')$：

$$
Q^*(s,a)=\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^*(s')].
$$

**第一个动作本身。** 对任意策略，$V^\pi(s)=\sum_a\pi(a\mid s)Q^\pi(s,a)\le\sum_a\pi(a\mid s)Q^*(s,a)\le\max_aQ^*(s,a)$，因为平均值不会超过其中最大的一项。把全部概率放在最好的动作上，之后也按最优方式行动，就能达到这个上界：

$$
V^*(s)=\max_aQ^*(s,a).
$$

把这两个关系互相代入，就得到上面的两个最优方程。这个论证也说明了已知 $Q^*$ 时如何行动：贪心策略 $\pi^*(s)=\arg\max_aQ^*(s,a)$ 是最优的，而且是确定性的。
