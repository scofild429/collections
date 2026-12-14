---
title: "I.A.01 Markov Decision Processes and Bellman Equations"
permalink: ai/reinforcement_learning/rl_mdp_and_bellman_equations_en
---

[[rl-mdp-and-bellman-equations_zh|I.A.01 中文版]] · [[artificial-intelligence/reinforcement-learning/planning/index|I.A.00 Planning with a known model]] · [[artificial-intelligence/reinforcement-learning/index|I.A–B.– Reinforcement Learning]]

Reinforcement learning studies an agent that observes states, chooses actions and receives rewards. This note defines the Markov decision process (MDP), the return, the value functions and the Bellman equations that the later methods solve or approximate. Equations use discrete states and actions for readability; in continuous settings, integrals replace the sums. Solving the equations with a known model is covered in [[rl-dynamic-programming_en|I.A.02 Dynamic Programming]], learning them from experience in [[rl-monte-carlo-and-temporal-difference_en|I.B.01 Monte Carlo and Temporal-Difference Learning]].

## 1. The Markov decision process

At time $t$, the agent observes state $S_t$, chooses action $A_t$, and receives reward $R_{t+1}$ and next state $S_{t+1}$.

| Symbol | Meaning |
|---|---|
| $\mathcal S$ | State space; $s$ is one state, not the entire set |
| $\mathcal A(s)$ | Actions available at state $s$ |
| $p(s',r\mid s,a)$ | Joint distribution of next state and reward |
| $\pi(a\mid s)$ | Stochastic policy; a deterministic policy chooses one action |
| $\rho_0$ | Initial-state distribution |
| $\gamma$ | Discount factor |

A state must contain enough information for the Markov assumption:

$$
p(S_{t+1},R_{t+1}\mid S_0,A_0,\ldots,S_t,A_t)
=p(S_{t+1},R_{t+1}\mid S_t,A_t).
$$

The separate transition and reward probabilities are marginals of this joint distribution; they need not be independent. A partial observation is not necessarily a Markov state.

## 2. Episodes and returns

A finite episode has $T$ actions and the trajectory $(S_0,A_0,R_1,\ldots,S_{T-1},A_{T-1},R_T,S_T)$. Its return from time $t$ is

$$
G_t=\sum_{k=0}^{T-t-1}\gamma^kR_{t+k+1}.
$$

For continuing tasks, the sum may be infinite. Bounded rewards and $0\le\gamma<1$ ensure a finite discounted return. Undiscounted episodic problems need suitable termination or integrability assumptions.

## 3. Value functions and advantage

Values are expectations **conditioned on the starting state (and action) and on the policy followed afterwards**:

$$
V^\pi(s)=\mathbb E_\pi[G_t\mid S_t=s],\qquad
Q^\pi(s,a)=\mathbb E_\pi[G_t\mid S_t=s,A_t=a].
$$

$V^\pi(s)$ is the expected return from a state; $Q^\pi(s,a)$ conditions additionally on the first action. The **advantage**

$$
A^\pi(s,a)=Q^\pi(s,a)-V^\pi(s)
$$

measures how much better action $a$ is than the policy's average action at that state.

## 4. Bellman expectation equations

$$
V^\pi(s)=\sum_a\pi(a\mid s)Q^\pi(s,a)
=\sum_a\pi(a\mid s)\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^\pi(s')],
$$

$$
Q^\pi(s,a)=\sum_{s',r}p(s',r\mid s,a)
\left[r+\gamma\sum_{a'}\pi(a'\mid s')Q^\pi(s',a')\right].
$$

Set terminal-state values to zero.

## 5. Bellman optimality equations

The optimality equations replace the policy's average over the next action with a maximum:

$$
V^*(s)=\max_a\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^*(s')],
$$

$$
Q^*(s,a)=\sum_{s',r}p(s',r\mid s,a)[r+\gamma\max_{a'}Q^*(s',a')].
$$
