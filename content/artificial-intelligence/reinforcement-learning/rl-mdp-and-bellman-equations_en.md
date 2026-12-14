---
title: "I-A-01 MDPs and Bellman"
permalink: ai/reinforcement_learning/rl_mdp_and_bellman_equations_en
---

[[rl-mdp-and-bellman-equations_zh|I-A-01 中文版]] · [[artificial-intelligence/reinforcement-learning/index|I-A Reinforcement learning]]

Reinforcement learning studies an agent that observes states, chooses actions and receives rewards. This note defines the Markov decision process (MDP), the return, the value functions and the Bellman equations that the later methods solve or approximate, and shows how each equation follows from the definitions. Equations use discrete states and actions for readability; in continuous settings, integrals replace the sums. Solving the equations with a known model is covered in [[rl-dynamic-programming_en|I-A-02 Dynamic Programming]], learning them from experience in [[rl-monte-carlo-and-temporal-difference_en|I-A-03 Monte Carlo and Temporal-Difference Learning]].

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

Taking the first reward out of the sum gives the recursion on which every Bellman equation rests:

$$
G_t=R_{t+1}+\gamma\sum_{k=0}^{T-t-2}\gamma^kR_{t+k+2}=R_{t+1}+\gamma G_{t+1}.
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

### 4.1 How the equation follows from the definitions

Start from the definition of $V^\pi$ and the recursion $G_t=R_{t+1}+\gamma G_{t+1}$ from [[#2. Episodes and returns|I-A-01 episodes and returns]]:

$$
V^\pi(s)=\mathbb E_\pi[R_{t+1}+\gamma G_{t+1}\mid S_t=s].
$$

**Step 1: average over the first action.** By the law of total expectation, split on $A_t=a$, which the policy chooses with probability $\pi(a\mid s)$. The conditional expectation that remains is $Q^\pi(s,a)$ by definition:

$$
V^\pi(s)=\sum_a\pi(a\mid s)\,\underbrace{\mathbb E_\pi[R_{t+1}+\gamma G_{t+1}\mid S_t=s,A_t=a]}_{Q^\pi(s,a)}.
$$

**Step 2: average over what the environment returns.** Given $(s,a)$, the next state and reward $(s',r)$ occur with probability $p(s',r\mid s,a)$:

$$
Q^\pi(s,a)=\sum_{s',r}p(s',r\mid s,a)\Big[r+\gamma\,\mathbb E_\pi[G_{t+1}\mid S_t=s,A_t=a,R_{t+1}=r,S_{t+1}=s']\Big].
$$

**Step 3: use the Markov property.** What happens after $S_{t+1}=s'$ depends only on $s'$ and on the same policy, so the inner expectation is $V^\pi(s')$:

$$
Q^\pi(s,a)=\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^\pi(s')].
$$

Substituting step 3 into step 1 gives the equation for $V^\pi$. Substituting $V^\pi(s')=\sum_{a'}\pi(a'\mid s')Q^\pi(s',a')$ into step 3 gives the equation for $Q^\pi$. In words: the value of a state is the expected reward of one step plus the discounted value of where that step leads.

### 4.2 Matrix form

For a finite MDP, write the policy's expected one-step reward and its state-transition matrix as

$$
r_\pi(s)=\sum_a\pi(a\mid s)\sum_{s',r}p(s',r\mid s,a)\,r,\qquad
P_\pi(s,s')=\sum_a\pi(a\mid s)\sum_rp(s',r\mid s,a).
$$

The Bellman expectation equation for all states at once is then a linear system:

$$
V^\pi=r_\pi+\gamma P_\pi V^\pi
\quad\Longrightarrow\quad
V^\pi=(I-\gamma P_\pi)^{-1}r_\pi.
$$

Each row of $P_\pi$ sums to one, so for $\gamma<1$ the matrix $I-\gamma P_\pi$ is invertible. [[rl-dynamic-programming_en|I-A-02 Dynamic Programming]] uses this notation.

## 5. Bellman optimality equations

The optimality equations replace the policy's average over the next action with a maximum:

$$
V^*(s)=\max_a\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^*(s')],
$$

$$
Q^*(s,a)=\sum_{s',r}p(s',r\mid s,a)[r+\gamma\max_{a'}Q^*(s',a')].
$$

### 5.1 Why a maximum appears

An optimal policy maximizes the value of every state: $V^*(s)=\max_\pi V^\pi(s)$ and $Q^*(s,a)=\max_\pi Q^\pi(s,a)$. Two observations give the equations.

**After the first action.** Steps 2 and 3 of [[#4.1 How the equation follows from the definitions|I-A-01 the derivation]] hold whatever the agent does after the first step. Acting optimally from $S_{t+1}$ on is worth $V^*(s')$:

$$
Q^*(s,a)=\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^*(s')].
$$

**The first action itself.** For any policy, $V^\pi(s)=\sum_a\pi(a\mid s)Q^\pi(s,a)\le\sum_a\pi(a\mid s)Q^*(s,a)\le\max_aQ^*(s,a)$, because an average cannot exceed its largest term. Putting all probability on the best action, and acting optimally afterwards, reaches this bound:

$$
V^*(s)=\max_aQ^*(s,a).
$$

Substituting each relation into the other gives the two optimality equations above. The argument also shows how to act once $Q^*$ is known: the greedy policy $\pi^*(s)=\arg\max_aQ^*(s,a)$ is optimal, and it is deterministic.
