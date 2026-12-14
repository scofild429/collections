---
title: "I-A-02 动态规划"
unlisted: true
permalink: ai/reinforcement_learning/rl_dynamic_programming_zh
---

[[rl-dynamic-programming_en|I-A-02 English]] · [[artificial-intelligence/reinforcement-learning/index|I-A 强化学习]]

已知状态转移和奖励模型时，可以对所有状态反复扫描来求解贝尔曼方程。本篇介绍这些迭代为什么收敛、价值迭代、策略迭代，以及介于两者之间的截断形式。方程的定义见 [[rl-mdp-and-bellman-equations_zh|I-A-01 马尔可夫决策过程与贝尔曼方程]]；不需要模型的学习方法见 [[rl-monte-carlo-and-temporal-difference_zh|I-A-03 蒙特卡洛与时序差分学习]]。

## 1. 迭代为什么收敛

动态规划使用状态转移和奖励模型。对于有限的折扣 MDP，贝尔曼算子是压缩映射（contraction）；下面各节常见的收敛结论都以此为依据。

把贝尔曼方程的右边写成作用在价值向量 $V$ 上的算子，$r_\pi$ 和 $P_\pi$ 见 [[rl-mdp-and-bellman-equations_zh#4.2 矩阵形式|I-A-01 矩阵形式]]：

$$
T_\pi V=r_\pi+\gamma P_\pi V,\qquad
(TV)(s)=\max_a\sum_{s',r}p(s',r\mid s,a)[r+\gamma V(s')].
$$

$V^\pi$ 是 $T_\pi$ 的不动点，因为 $T_\pi V^\pi=V^\pi$ 正是它的贝尔曼方程；$V^*$ 是 $T$ 的不动点。

**$T_\pi$ 会缩短距离。** 对两个价值向量 $U$ 和 $V$，奖励项相互抵消：

$$
T_\pi U-T_\pi V=\gamma P_\pi(U-V).
$$

$P_\pi$ 的每一行都是一个概率分布，所以 $P_\pi(U-V)$ 的每个分量都是 $U-V$ 各分量的加权平均，其绝对值不会超过其中最大的一个。记 $\|x\|_\infty=\max_s|x(s)|$：

$$
\|T_\pi U-T_\pi V\|_\infty\le\gamma\|U-V\|_\infty.
$$

**$T$ 同样会缩短距离。** 取最大值只多了一步：$|\max_af(a)-\max_ag(a)|\le\max_a|f(a)-g(a)|$；之后对每个动作套用同样的平均论证即可。

**结论。** 由巴拿赫不动点定理，以因子 $\gamma<1$ 缩短距离的算子恰有一个不动点，从任意有界的 $V_0$ 出发反复作用，会以几何速度接近它：

$$
\|V_k-V^*\|_\infty\le\gamma^k\|V_0-V^*\|_\infty.
$$

当 $\gamma=0.9$ 时，误差每缩小到十分之一大约需要 22 次扫描，因为 $0.9^{22}\approx0.098$。反复作用 $T$ 就是价值迭代（第 2 节）；反复作用 $T_\pi$ 就是迭代式策略评估（第 3 节）。

## 2. 价值迭代

从有界的 $V_0$ 开始，反复执行

$$
V_{k+1}(s)=\max_a\sum_{s',r}p(s',r\mid s,a)[r+\gamma V_k(s')].
$$

取得最大值的动作定义了一个贪心策略。另外存一张 Q 表是可选的：对各个动作的一步前瞻可以由 $V_k$ 和模型直接算出。

用第 1 节的矩阵记号，一次迭代就是先选出贪心策略，再对这个策略做一次评估扫描：

$$
\pi_{k+1}=\arg\max_\pi\,(r_\pi+\gamma P_\pi V_k),\qquad
V_{k+1}=r_{\pi_{k+1}}+\gamma P_{\pi_{k+1}}V_k.
$$

对策略取最大值是逐个状态进行的，所以它等于上面对动作取的最大值。迭代过程中，$V_k$ 不一定是任何策略的价值。

## 3. 策略迭代

```mermaid
flowchart LR
    E["评估当前策略"] --> I["改进：按其价值贪心选择动作"]
    I -->|"策略有变化"| E
    I -->|"策略稳定"| S["停止"]
```

1. **评估固定策略：** 求解 $V^\pi=r_\pi+\gamma P_\pi V^\pi$。在有限问题中，可以直接解线性方程组 $(I-\gamma P_\pi)V^\pi=r_\pi$，也可以迭代更新到选定的容差。
2. **改进：** 在每个状态选择使 $\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^\pi(s')]$ 最大的动作。
3. 重复以上步骤，直到策略稳定；出现平局时采用一致的取舍规则。

评估在理论上的收敛，并不要求计算机真的执行无穷多步。实际使用停止容差，得到的是近似评估。

### 3.1 为什么贪心改进不会让策略变差

设 $\pi'$ 按 $Q^\pi$ 贪心地选择动作。在每个状态上，它的动作至少不比旧策略的平均动作差：

$$
Q^\pi(s,\pi'(s))=\max_aQ^\pi(s,a)\ge\sum_a\pi(a\mid s)Q^\pi(s,a)=V^\pi(s).
$$

沿着 $\pi'$ 在之后的每个状态上反复使用同一个不等式：

$$
\begin{aligned}
V^\pi(s)&\le Q^\pi(s,\pi'(s))=\mathbb E_{\pi'}[R_{t+1}+\gamma V^\pi(S_{t+1})\mid S_t=s]\\
&\le\mathbb E_{\pi'}[R_{t+1}+\gamma R_{t+2}+\gamma^2V^\pi(S_{t+2})\mid S_t=s]\\
&\le\cdots\le\mathbb E_{\pi'}[G_t\mid S_t=s]=V^{\pi'}(s).
\end{aligned}
$$

这就是策略改进定理：在每个状态上 $V^{\pi'}\ge V^\pi$。有限 MDP 只有有限个确定性策略，所以在一致的平局取舍规则下，循环一定会停止。当贪心步骤不再改变策略时，每个状态都满足 $V^\pi(s)=\max_aQ^\pi(s,a)$，这正是贝尔曼最优方程，所以最终的策略是最优的。

## 4. 截断（修正）策略迭代

在两次贪心改进之间只做有限次评估扫描。采用对应的“先贪心、再做一次回溯”约定时，只扫描一次就得到价值迭代，精确评估则得到策略迭代。要让这种对应成立，顺序和初始化必须一致。

用第 1 节的记号，每一轮先选出贪心策略，再从当前价值出发把它的评估算子作用 $j$ 次：

$$
\pi_{k+1}=\arg\max_\pi\,(r_\pi+\gamma P_\pi V_k),\qquad
V_{k+1}=T_{\pi_{k+1}}^{\,j}V_k.
$$

$j=1$ 就是价值迭代（第 2 节）；$j\to\infty$ 时 $V_{k+1}=V^{\pi_{k+1}}$，就是策略迭代（第 3 节）。介于两者之间的 $j$，是在每次评估的开销和改进的轮数之间取舍。
