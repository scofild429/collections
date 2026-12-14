---
title: "I.A.02 动态规划：价值迭代与策略迭代"
unlisted: true
permalink: ai/reinforcement_learning/rl_dynamic_programming_zh
---

[[rl-dynamic-programming_en|I.A.02 English]] · [[artificial-intelligence/reinforcement-learning/planning/index|I.A.00 基于模型的规划]] · [[artificial-intelligence/reinforcement-learning/index|I.A–B.– 强化学习]]

已知状态转移和奖励模型时，可以对所有状态反复扫描来求解贝尔曼方程。本篇介绍这些迭代为什么收敛、价值迭代、策略迭代，以及介于两者之间的截断形式。方程的定义见 [[rl-mdp-and-bellman-equations_zh|I.A.01 马尔可夫决策过程与贝尔曼方程]]；不需要模型的学习方法见 [[rl-monte-carlo-and-temporal-difference_zh|I.B.01 蒙特卡洛与时序差分学习]]。

## 1. 迭代为什么收敛

动态规划使用状态转移和奖励模型。对于有限的折扣 MDP，贝尔曼算子是压缩映射（contraction）；下面各节常见的收敛结论都以此为依据。

## 2. 价值迭代

从有界的 $V_0$ 开始，反复执行

$$
V_{k+1}(s)=\max_a\sum_{s',r}p(s',r\mid s,a)[r+\gamma V_k(s')].
$$

取得最大值的动作定义了一个贪心策略。另外存一张 Q 表是可选的：对各个动作的一步前瞻可以由 $V_k$ 和模型直接算出。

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

## 4. 截断（修正）策略迭代

在两次贪心改进之间只做有限次评估扫描。采用对应的“先贪心、再做一次回溯”约定时，只扫描一次就得到价值迭代，精确评估则得到策略迭代。要让这种对应成立，顺序和初始化必须一致。
