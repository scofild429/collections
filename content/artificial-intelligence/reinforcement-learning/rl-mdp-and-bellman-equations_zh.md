---
title: "I-A-01 MDP 与贝尔曼方程"
unlisted: true
permalink: ai/reinforcement_learning/rl_mdp_and_bellman_equations_zh
---

[[rl-mdp-and-bellman-equations_en|I-A-01 English]] · [[artificial-intelligence/reinforcement-learning/index|I-A 强化学习]]

**强化学习**（reinforcement learning，RL）讲的是通过反复试错来学习。一个 **智能体**（agent，比如机器人、玩游戏的人、一个程序）看看自己所处的情况（**状态**，state），挑一个 **动作**（action），然后得到一个分数（**奖励**，reward）。时间长了，它应该学会哪些动作划算。

这一篇介绍基本概念：马尔可夫决策过程（Markov decision process，MDP）、**回报**（return，总奖励）、价值函数，以及后面所有方法要求解或近似的贝尔曼方程（Bellman equation）。它也一步一步地说明每个方程是怎么从定义推出来的。为了好读，公式用可数的状态和动作；如果是连续的，就把求和换成积分。知道世界怎么运作时，怎样求解这些方程见 [[rl-dynamic-programming_zh|I-A-02 动态规划]]；怎样从经验中学出它们见 [[rl-monte-carlo-and-temporal-difference_zh|I-A-03 蒙特卡洛与时序差分学习]]。

## 1. 马尔可夫决策过程

**MDP** 是描述智能体所处世界的标准方式。在每个时刻 $t$，智能体看到状态 $S_t$，挑一个动作 $A_t$。世界回给它一个奖励 $R_{t+1}$ 和一个新状态 $S_{t+1}$。然后重复。

| 符号 | 含义 |
|---|---|
| $\mathcal S$ | 所有可能的状态；$s$ 是其中一个状态，不是整个集合 |
| $\mathcal A(s)$ | 在状态 $s$ 下能采取的动作 |
| $p(s',r\mid s,a)$ | 每种“下一个状态加奖励”的组合出现的可能性（世界的 **模型**） |
| $\pi(a\mid s)$ | **策略**（policy）：智能体选每个动作的可能性。确定性策略总是只选一个动作 |
| $\rho_0$ | 每个起始状态出现的可能性 |
| $\gamma$ | 折扣因子：奖励每晚来一步，就少算多少 |

**马尔可夫假设**（Markov assumption）是说，当前状态已经告诉你对未来要紧的一切；你是怎么走到这里的，不会再提供任何信息。所以一个状态必须装有足够的信息，让这一点成立：

$$
p(S_{t+1},R_{t+1}\mid S_0,A_0,\ldots,S_t,A_t)
=p(S_{t+1},R_{t+1}\mid S_t,A_t).
$$

光是下一个状态的概率，或者光是奖励的概率，都可以从这个联合分布里读出来。它们不一定相互独立。如果智能体只看到情况的一部分（部分观测），它看到的不一定是一个马尔可夫状态。

## 2. 回合与回报

一个 **回合**（episode）是完整的一次运行，比如一局游戏。一个有限的回合包含 $T$ 个动作，可以写成一条序列（**轨迹**，trajectory）$(S_0,A_0,R_1,\ldots,S_{T-1},A_{T-1},R_T,S_T)$。从时刻 $t$ 起的 **回报**，是之后还会来的所有奖励，每个奖励每晚来一步，就乘一次 $\gamma$：

$$
G_t=\sum_{k=0}^{T-t-1}\gamma^kR_{t+k+1}.
$$

把第一个奖励从求和里提出来，剩下的就是 $\gamma$ 乘以下一步起的回报。每个贝尔曼方程都建立在这一行事实上：

$$
G_t=R_{t+1}+\gamma\sum_{k=0}^{T-t-2}\gamma^kR_{t+k+2}=R_{t+1}+\gamma G_{t+1}.
$$

对于永远不结束的任务，这个和有无穷多项。如果奖励不会无限增长，且 $0\le\gamma<1$，打过折扣的和仍然是有限的。不打折扣时，你需要额外的假设，比如回合总会结束。

## 3. 价值函数与优势

**价值**（value）是你平均能期望拿到的回报，**从某个给定的状态（和动作）出发，之后一直按策略走**：

$$
V^\pi(s)=\mathbb E_\pi[G_t\mid S_t=s],\qquad
Q^\pi(s,a)=\mathbb E_\pi[G_t\mid S_t=s,A_t=a].
$$

$V^\pi(s)$ 是从状态 $s$ 出发的期望回报。$Q^\pi(s,a)$ 是在这个状态先采取动作 $a$ 时的期望回报。**优势**（advantage）

$$
A^\pi(s,a)=Q^\pi(s,a)-V^\pi(s)
$$

说的是动作 $a$ 比策略在这个状态下的平均表现好多少。

## 4. 贝尔曼期望方程

这些方程是说：一个状态的价值，等于你预计下一步拿到的奖励，加上你落脚之处打过折扣的价值：

$$
V^\pi(s)=\sum_a\pi(a\mid s)Q^\pi(s,a)
=\sum_a\pi(a\mid s)\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^\pi(s')],
$$

$$
Q^\pi(s,a)=\sum_{s',r}p(s',r\mid s,a)
\left[r+\gamma\sum_{a'}\pi(a'\mid s')Q^\pi(s',a')\right].
$$

回合结束时所在的状态，价值为零。

### 4.1 方程如何从定义推出

从 $V^\pi$ 的定义和 [[#2. 回合与回报|I-A-01 回合与回报]] 中的递推 $G_t=R_{t+1}+\gamma G_{t+1}$ 出发：

$$
V^\pi(s)=\mathbb E_\pi[R_{t+1}+\gamma G_{t+1}\mid S_t=s].
$$

**第 1 步：对第一个动作求平均。** 平均值可以分情况算，再把各种情况合起来（**全期望公式**，law of total expectation）。按第一个动作 $A_t=a$ 分开，策略以概率 $\pi(a\mid s)$ 选它。每种情况剩下的部分，按定义就是 $Q^\pi(s,a)$：

$$
V^\pi(s)=\sum_a\pi(a\mid s)\,\underbrace{\mathbb E_\pi[R_{t+1}+\gamma G_{t+1}\mid S_t=s,A_t=a]}_{Q^\pi(s,a)}.
$$

**第 2 步：对世界接下来的反应求平均。** 给定 $(s,a)$，下一个状态和奖励 $(s',r)$ 以概率 $p(s',r\mid s,a)$ 出现：

$$
Q^\pi(s,a)=\sum_{s',r}p(s',r\mid s,a)\Big[r+\gamma\,\mathbb E_\pi[G_{t+1}\mid S_t=s,A_t=a,R_{t+1}=r,S_{t+1}=s']\Big].
$$

**第 3 步：利用马尔可夫性。** $S_{t+1}=s'$ 之后的一切只取决于 $s'$ 和同一个策略，和你是怎么走到这里的无关。所以里面那层平均就是 $V^\pi(s')$：

$$
Q^\pi(s,a)=\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^\pi(s')].
$$

把第 3 步代入第 1 步，就得到 $V^\pi$ 的方程；把 $V^\pi(s')=\sum_{a'}\pi(a'\mid s')Q^\pi(s',a')$ 代入第 3 步，就得到 $Q^\pi$ 的方程。换句话说：一个状态的价值，等于走一步的期望奖励，加上这一步到达之处的折扣价值。

### 4.2 矩阵形式

当状态只有有限多个时，可以用向量和矩阵把所有状态的方程一次写出来。把策略在每个状态的一步期望奖励记为 $r_\pi$，把它从每个状态走到每个其他状态的概率表（**转移矩阵**，transition matrix）记为 $P_\pi$：

$$
r_\pi(s)=\sum_a\pi(a\mid s)\sum_{s',r}p(s',r\mid s,a)\,r,\qquad
P_\pi(s,s')=\sum_a\pi(a\mid s)\sum_rp(s',r\mid s,a).
$$

于是所有状态的贝尔曼期望方程合起来，就是一组普通的线性方程，可以直接求解：

$$
V^\pi=r_\pi+\gamma P_\pi V^\pi
\quad\Longrightarrow\quad
V^\pi=(I-\gamma P_\pi)^{-1}r_\pi.
$$

$P_\pi$ 的每一行之和为 1，所以当 $\gamma<1$ 时矩阵 $I-\gamma P_\pi$ 可逆。[[rl-dynamic-programming_zh|I-A-02 动态规划]] 使用这套记号。

## 5. 贝尔曼最优方程

最好的价值也遵循同样的模式，只是把策略对动作的平均，换成了最好的那个动作（取最大值）：

$$
V^*(s)=\max_a\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^*(s')],
$$

$$
Q^*(s,a)=\sum_{s',r}p(s',r\mid s,a)[r+\gamma\max_{a'}Q^*(s',a')].
$$

### 5.1 为什么出现最大值

**最优策略**（optimal policy）在每个状态都拿到最高的价值：$V^*(s)=\max_\pi V^\pi(s)$，$Q^*(s,a)=\max_\pi Q^\pi(s,a)$。由两点观察就能得到这两个方程。

**第一个动作之后。** [[#4.1 方程如何从定义推出|I-A-01 推导]] 的第 2、3 步，不管智能体第一步之后怎么做都成立。从 $S_{t+1}$ 起按最好的方式行动，价值是 $V^*(s')$：

$$
Q^*(s,a)=\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^*(s')].
$$

**第一个动作本身。** 对任意策略，$V^\pi(s)=\sum_a\pi(a\mid s)Q^\pi(s,a)\le\sum_a\pi(a\mid s)Q^*(s,a)\le\max_aQ^*(s,a)$，因为平均值永远不会比其中最大的那一项还大。总是选最好的动作，之后也按最好的方式行动，就能达到这个上限：

$$
V^*(s)=\max_aQ^*(s,a).
$$

把这两个关系互相代入，就得到上面的两个最优方程。这个论证也告诉你，知道 $Q^*$ 之后该怎么行动：在每个状态，选 $Q^*$ 最高的动作。这个 **贪心**（greedy）策略 $\pi^*(s)=\arg\max_aQ^*(s,a)$ 是最优的，而且它从来不需要随机地选。
