---
title: "I-A-02 Dynamic Programming"
permalink: ai/reinforcement_learning/rl_dynamic_programming_en
---

[[rl-dynamic-programming_zh|I-A-02 中文版]] · [[artificial-intelligence/reinforcement-learning/index|I-A Reinforcement learning]]

When the transition and reward model is known, the Bellman equations can be solved by repeated sweeps over the states. This note covers why these iterations converge, value iteration, policy iteration and the truncated form between the two. The equations are defined in [[rl-mdp-and-bellman-equations_en|I-A-01 Markov Decision Processes and Bellman Equations]]; methods that learn without a model are in [[rl-monte-carlo-and-temporal-difference_en|I-A-03 Monte Carlo and Temporal-Difference Learning]].

## 1. Why the iterations converge

Dynamic programming uses the transition and reward model. For a finite discounted MDP, the Bellman operators are contractions; this supports the usual convergence statements in the sections below.

Write the right-hand sides of the Bellman equations as operators on a value vector $V$, with $r_\pi$ and $P_\pi$ from [[rl-mdp-and-bellman-equations_en#4.2 Matrix form|I-A-01 the matrix form]]:

$$
T_\pi V=r_\pi+\gamma P_\pi V,\qquad
(TV)(s)=\max_a\sum_{s',r}p(s',r\mid s,a)[r+\gamma V(s')].
$$

$V^\pi$ is the fixed point of $T_\pi$, since $T_\pi V^\pi=V^\pi$ is its Bellman equation, and $V^*$ is the fixed point of $T$.

**$T_\pi$ shrinks distances.** For two value vectors $U$ and $V$, the rewards cancel:

$$
T_\pi U-T_\pi V=\gamma P_\pi(U-V).
$$

Each row of $P_\pi$ is a probability distribution, so each entry of $P_\pi(U-V)$ is an average of entries of $U-V$ and cannot exceed the largest of them in absolute value. With $\|x\|_\infty=\max_s|x(s)|$:

$$
\|T_\pi U-T_\pi V\|_\infty\le\gamma\|U-V\|_\infty.
$$

**$T$ shrinks distances too.** The maximum adds one step, $|\max_af(a)-\max_ag(a)|\le\max_a|f(a)-g(a)|$; after it, the same averaging argument applies to each action.

**Consequence.** By the Banach fixed-point theorem, an operator that shrinks distances by the factor $\gamma<1$ has exactly one fixed point, and repeated application from any bounded $V_0$ approaches it geometrically:

$$
\|V_k-V^*\|_\infty\le\gamma^k\|V_0-V^*\|_\infty.
$$

With $\gamma=0.9$, reducing the error tenfold takes about 22 sweeps, since $0.9^{22}\approx0.098$. Repeating $T$ is value iteration (§2); repeating $T_\pi$ is iterative policy evaluation (§3).

## 2. Value iteration

Starting from a bounded $V_0$, repeatedly apply

$$
V_{k+1}(s)=\max_a\sum_{s',r}p(s',r\mid s,a)[r+\gamma V_k(s')].
$$

The maximizing action defines a greedy policy. A separately stored Q-table is optional: the one-step lookahead over actions can be computed from $V_k$ and the model.

In the matrix notation of §1, one iteration is a greedy policy choice followed by a single evaluation sweep for that policy:

$$
\pi_{k+1}=\arg\max_\pi\,(r_\pi+\gamma P_\pi V_k),\qquad
V_{k+1}=r_{\pi_{k+1}}+\gamma P_{\pi_{k+1}}V_k.
$$

The maximum over policies is taken state by state, so it equals the maximum over actions above. While the iteration runs, $V_k$ need not be the value of any policy.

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

### 3.1 Why the greedy step never makes the policy worse

Let $\pi'$ act greedily on $Q^\pi$. In every state, its action is at least as good as the old policy's average action:

$$
Q^\pi(s,\pi'(s))=\max_aQ^\pi(s,a)\ge\sum_a\pi(a\mid s)Q^\pi(s,a)=V^\pi(s).
$$

Apply the same inequality at each later state while following $\pi'$:

$$
\begin{aligned}
V^\pi(s)&\le Q^\pi(s,\pi'(s))=\mathbb E_{\pi'}[R_{t+1}+\gamma V^\pi(S_{t+1})\mid S_t=s]\\
&\le\mathbb E_{\pi'}[R_{t+1}+\gamma R_{t+2}+\gamma^2V^\pi(S_{t+2})\mid S_t=s]\\
&\le\cdots\le\mathbb E_{\pi'}[G_t\mid S_t=s]=V^{\pi'}(s).
\end{aligned}
$$

This is the policy improvement theorem: $V^{\pi'}\ge V^\pi$ in every state. A finite MDP has finitely many deterministic policies, so with consistent tie-breaking the loop stops. When the greedy step no longer changes the policy, $V^\pi(s)=\max_aQ^\pi(s,a)$ holds in every state. That is the Bellman optimality equation, so the final policy is optimal.

## 4. Truncated (modified) policy iteration

Use a finite number of evaluation sweeps between greedy improvements. With the corresponding greedy-then-one-backup convention, one sweep yields value iteration, and exact evaluation yields policy iteration. The ordering and initialization must match when making this equivalence.

In the notation of §1, each round chooses the greedy policy and then applies its evaluation operator $j$ times, starting from the current values:

$$
\pi_{k+1}=\arg\max_\pi\,(r_\pi+\gamma P_\pi V_k),\qquad
V_{k+1}=T_{\pi_{k+1}}^{\,j}V_k.
$$

$j=1$ is value iteration (§2), and $j\to\infty$ gives $V_{k+1}=V^{\pi_{k+1}}$, policy iteration (§3). Values in between trade the cost of each evaluation against the number of improvement rounds.
