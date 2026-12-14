---
title: "I.A.02 Dynamic Programming: Value and Policy Iteration"
permalink: ai/reinforcement_learning/rl_dynamic_programming_en
---

[[rl-dynamic-programming_zh|I.A.02 中文版]] · [[artificial-intelligence/reinforcement-learning/planning/index|I.A.00 Planning with a known model]] · [[artificial-intelligence/reinforcement-learning/index|I.A–B.– Reinforcement Learning]]

When the transition and reward model is known, the Bellman equations can be solved by repeated sweeps over the states. This note covers why these iterations converge, value iteration, policy iteration and the truncated form between the two. The equations are defined in [[rl-mdp-and-bellman-equations_en|I.A.01 Markov Decision Processes and Bellman Equations]]; methods that learn without a model are in [[rl-monte-carlo-and-temporal-difference_en|I.B.01 Monte Carlo and Temporal-Difference Learning]].

## 1. Why the iterations converge

Dynamic programming uses the transition and reward model. For a finite discounted MDP, the Bellman operators are contractions; this supports the usual convergence statements in the sections below.

## 2. Value iteration

Starting from a bounded $V_0$, repeatedly apply

$$
V_{k+1}(s)=\max_a\sum_{s',r}p(s',r\mid s,a)[r+\gamma V_k(s')].
$$

The maximizing action defines a greedy policy. A separately stored Q-table is optional: the one-step lookahead over actions can be computed from $V_k$ and the model.

## 3. Policy iteration

```mermaid
flowchart LR
    E["Evaluate the current policy"] --> I["Improve: act greedily on its values"]
    I -->|"policy changed"| E
    I -->|"policy stable"| S["Stop"]
```

1. **Evaluate a fixed policy:** solve $V^\pi=r_\pi+\gamma P_\pi V^\pi$. In finite problems this can be a linear solve, $(I-\gamma P_\pi)V^\pi=r_\pi$, or iterative updates to a chosen tolerance.
2. **Improve:** in each state, choose an action that maximizes $\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^\pi(s')]$.
3. Repeat until the policy is stable, using consistent tie-breaking.

Theoretical convergence of evaluation does not require a computer to execute literally infinitely many steps. Practical stopping tolerances give approximate evaluation.

## 4. Truncated (modified) policy iteration

Use a finite number of evaluation sweeps between greedy improvements. With the corresponding greedy-then-one-backup convention, one sweep yields value iteration, and exact evaluation yields policy iteration. The ordering and initialization must match when making this equivalence.
