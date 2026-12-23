---
title: "I-A-02 Dynamic Programming"
permalink: ai/reinforcement_learning/rl_dynamic_programming_en
---

[[rl-dynamic-programming_zh|I-A-02 中文版]] · [[artificial-intelligence/reinforcement-learning/index|I-A Reinforcement learning]]

If you know exactly how the world works, meaning the chances of every next state and reward (the **model**), you don't need trial and error. You can solve the Bellman equations by going over all the states again and again (**sweeps**), improving the estimates each time. This is called **dynamic programming**.

This page explains why the repeated sweeps settle on the right answer, then covers value iteration, policy iteration and the cut-down version in between. The equations are defined in [[rl-mdp-and-bellman-equations_en|I-A-01 Markov Decision Processes and Bellman Equations]]. Methods that learn without a model are in [[rl-monte-carlo-and-temporal-difference_en|I-A-03 Monte Carlo and Temporal-Difference Learning]].

## 1. Why the iterations converge

The short answer: each sweep brings any two guesses closer together by a fixed factor $\gamma$. A map with that property is a **contraction**, and repeating a contraction always lands on one single answer. Here's why.

Treat the right-hand side of each Bellman equation as an **operator**: something that takes a list of values $V$ (one per state) and returns a new list. With $r_\pi$ and $P_\pi$ from [[rl-mdp-and-bellman-equations_en#4.2 Matrix form|I-A-01 the matrix form]]:

$$
T_\pi V=r_\pi+\gamma P_\pi V,\qquad
(TV)(s)=\max_a\sum_{s',r}p(s',r\mid s,a)[r+\gamma V(s')].
$$

$V^\pi$ is a **fixed point** of $T_\pi$, a list that the operator leaves unchanged, because $T_\pi V^\pi=V^\pi$ is exactly its Bellman equation. In the same way, $V^*$ is the fixed point of $T$.

**$T_\pi$ shrinks distances.** Apply it to two value lists $U$ and $V$ and subtract. The rewards cancel:

$$
T_\pi U-T_\pi V=\gamma P_\pi(U-V).
$$

Each row of $P_\pi$ is a set of probabilities, so each entry of $P_\pi(U-V)$ is an average of the entries of $U-V$. An average can't be bigger than the largest entry, ignoring signs. Measure the distance between two lists by their biggest difference, $\|x\|_\infty=\max_s|x(s)|$:

$$
\|T_\pi U-T_\pi V\|_\infty\le\gamma\|U-V\|_\infty.
$$

**$T$ shrinks distances too.** The maximum adds one step: the best of one list and the best of another can't differ by more than the biggest difference between them, $|\max_af(a)-\max_ag(a)|\le\max_a|f(a)-g(a)|$. After that, the same averaging argument works for each action.

**What follows.** By the **Banach fixed-point theorem**, an operator that shrinks distances by a factor $\gamma<1$ has exactly one fixed point. Applying it again and again, from any starting list $V_0$ with no infinite values, gets closer to that point by the factor $\gamma$ each time:

$$
\|V_k-V^*\|_\infty\le\gamma^k\|V_0-V^*\|_\infty.
$$

With $\gamma=0.9$, making the error ten times smaller takes about 22 sweeps, because $0.9^{22}\approx0.098$. Repeating $T$ is value iteration (§2); repeating $T_\pi$ is policy evaluation by sweeps (§3).

## 2. Value iteration

Start from any guess $V_0$ (with no infinite values) and keep applying

$$
V_{k+1}(s)=\max_a\sum_{s',r}p(s',r\mid s,a)[r+\gamma V_k(s')].
$$

The action that gives the maximum is the greedy choice, and choosing it everywhere gives a greedy policy. You don't have to store a separate table of $Q$ values: looking one step ahead over the actions can be worked out from $V_k$ and the model.

In the matrix notation of §1, one round is: pick the greedy policy, then do one evaluation sweep for it:

$$
\pi_{k+1}=\arg\max_\pi\,(r_\pi+\gamma P_\pi V_k),\qquad
V_{k+1}=r_{\pi_{k+1}}+\gamma P_{\pi_{k+1}}V_k.
$$

The best policy is picked one state at a time, so this is the same as the maximum over actions above. While the sweeps are still going, $V_k$ doesn't have to be the value of any actual policy.

## 3. Policy iteration

```mermaid
flowchart LR
    E["Evaluate the current policy"] --> I["Improve: act greedily on its values"]
    I -->|"policy changed"| E
    I -->|"policy stable"| S["Stop"]
```

Policy iteration takes turns between two jobs: work out how good the current policy is, then improve it.

1. **Evaluate the current policy:** solve $V^\pi=r_\pi+\gamma P_\pi V^\pi$. With finitely many states, you can solve the linear equations $(I-\gamma P_\pi)V^\pi=r_\pi$ directly, or sweep until the values change by less than a chosen amount.
2. **Improve:** in each state, pick an action that gives the largest $\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^\pi(s')]$.
3. Repeat until the policy stops changing. When two actions tie, always break the tie the same way.

The theory talks about infinitely many sweeps, but no computer has to run forever. In practice you stop when the changes are small enough, and the evaluation is then a close approximation.

### 3.1 Why the greedy step never makes the policy worse

Let the new policy $\pi'$ pick the action with the highest $Q^\pi$ in each state. In every state, its choice is at least as good as the old policy's average:

$$
Q^\pi(s,\pi'(s))=\max_aQ^\pi(s,a)\ge\sum_a\pi(a\mid s)Q^\pi(s,a)=V^\pi(s).
$$

Now use the same inequality again at each later state, following $\pi'$ all the way:

$$
\begin{aligned}
V^\pi(s)&\le Q^\pi(s,\pi'(s))=\mathbb E_{\pi'}[R_{t+1}+\gamma V^\pi(S_{t+1})\mid S_t=s]\\
&\le\mathbb E_{\pi'}[R_{t+1}+\gamma R_{t+2}+\gamma^2V^\pi(S_{t+2})\mid S_t=s]\\
&\le\cdots\le\mathbb E_{\pi'}[G_t\mid S_t=s]=V^{\pi'}(s).
\end{aligned}
$$

This is the **policy improvement theorem**: $V^{\pi'}\ge V^\pi$ in every state. With finitely many states and actions there are only finitely many deterministic policies, so if ties are always broken the same way, the loop has to stop. When the greedy step no longer changes the policy, $V^\pi(s)=\max_aQ^\pi(s,a)$ in every state. That's the Bellman optimality equation, so the final policy is optimal.

## 4. Truncated (modified) policy iteration

Fully evaluating each policy is often wasteful. The middle way is to do only a fixed number of evaluation sweeps between improvements. If each round means "pick greedily, then sweep", one sweep per round gives value iteration, and evaluating fully gives policy iteration. For this to line up exactly, the order of the steps and the starting values have to match.

In the notation of §1, each round picks the greedy policy and then applies its evaluation operator $j$ times, starting from the current values:

$$
\pi_{k+1}=\arg\max_\pi\,(r_\pi+\gamma P_\pi V_k),\qquad
V_{k+1}=T_{\pi_{k+1}}^{\,j}V_k.
$$

$j=1$ is value iteration (§2), and letting $j$ grow without limit gives $V_{k+1}=V^{\pi_{k+1}}$, which is policy iteration (§3). Values in between trade cheaper evaluations against more rounds of improvement.
