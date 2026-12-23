---
title: "I-A-01 MDPs and Bellman"
permalink: ai/reinforcement_learning/rl_mdp_and_bellman_equations_en
---

[[rl-mdp-and-bellman-equations_zh|I-A-01 中文版]] · [[artificial-intelligence/reinforcement-learning/index|I-A Reinforcement learning]]

**Reinforcement learning** (RL) is about learning by trial and error. An **agent** (a robot, a game player, a program) looks at its situation (the **state**), picks an **action** and gets a score (a **reward**). Over time it should learn which actions pay off.

This page sets up the basic language: the Markov decision process (MDP), the **return** (total reward), the value functions and the Bellman equations that all later methods solve or approximate. It also shows step by step how each equation follows from the definitions. The equations use a countable set of states and actions to keep them readable; with continuous ones, integrals take the place of sums. Solving the equations when you know how the world works is covered in [[rl-dynamic-programming_en|I-A-02 Dynamic Programming]]; learning them from experience is in [[rl-monte-carlo-and-temporal-difference_en|I-A-03 Monte Carlo and Temporal-Difference Learning]].

## 1. The Markov decision process

An **MDP** is the standard way to describe the agent's world. At each time step $t$, the agent sees the state $S_t$ and picks an action $A_t$. The world answers with a reward $R_{t+1}$ and a new state $S_{t+1}$. Then it repeats.

| Symbol | Meaning |
|---|---|
| $\mathcal S$ | All possible states; $s$ is one state, not the whole set |
| $\mathcal A(s)$ | The actions you can take in state $s$ |
| $p(s',r\mid s,a)$ | How likely each combination of next state and reward is (the **model** of the world) |
| $\pi(a\mid s)$ | The **policy**: how likely the agent is to pick each action. A deterministic policy always picks one action |
| $\rho_0$ | How likely each starting state is |
| $\gamma$ | Discount factor: how much less a reward counts for each step it's delayed |

The **Markov assumption** says the present state tells you everything that matters for the future; how you got there adds nothing. So a state must hold enough information for this to be true:

$$
p(S_{t+1},R_{t+1}\mid S_0,A_0,\ldots,S_t,A_t)
=p(S_{t+1},R_{t+1}\mid S_t,A_t).
$$

The chances of the next state alone, or of the reward alone, can be read off from this combined distribution. They don't have to be independent of each other. If the agent only sees part of the situation (a partial observation), what it sees isn't necessarily a Markov state.

## 2. Episodes and returns

An **episode** is one complete run, such as one game. A finite episode has $T$ actions and the sequence (**trajectory**) $(S_0,A_0,R_1,\ldots,S_{T-1},A_{T-1},R_T,S_T)$. The **return** from time $t$ is all the rewards still to come, each one discounted by $\gamma$ once for every step it's delayed:

$$
G_t=\sum_{k=0}^{T-t-1}\gamma^kR_{t+k+1}.
$$

Pull the first reward out of the sum, and what's left is $\gamma$ times the return from the next step. Every Bellman equation rests on this one-line fact:

$$
G_t=R_{t+1}+\gamma\sum_{k=0}^{T-t-2}\gamma^kR_{t+k+2}=R_{t+1}+\gamma G_{t+1}.
$$

For tasks that never end, the sum has infinitely many terms. If rewards can't grow without limit and $0\le\gamma<1$, the discounted sum still stays finite. Without discounting, you need extra assumptions, for example that episodes always end.

## 3. Value functions and advantage

A **value** is the return you can expect on average, **starting from a given state (and action) and following the policy from then on**:

$$
V^\pi(s)=\mathbb E_\pi[G_t\mid S_t=s],\qquad
Q^\pi(s,a)=\mathbb E_\pi[G_t\mid S_t=s,A_t=a].
$$

$V^\pi(s)$ is the expected return starting in state $s$. $Q^\pi(s,a)$ is the expected return if you first take action $a$ in that state. The **advantage**

$$
A^\pi(s,a)=Q^\pi(s,a)-V^\pi(s)
$$

says how much better action $a$ is than what the policy does on average in that state.

## 4. Bellman expectation equations

These equations say that a state's value equals the reward you expect for the next step plus the discounted value of where you land:

$$
V^\pi(s)=\sum_a\pi(a\mid s)Q^\pi(s,a)
=\sum_a\pi(a\mid s)\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^\pi(s')],
$$

$$
Q^\pi(s,a)=\sum_{s',r}p(s',r\mid s,a)
\left[r+\gamma\sum_{a'}\pi(a'\mid s')Q^\pi(s',a')\right].
$$

A state where the episode ends has value zero.

### 4.1 How the equation follows from the definitions

Start from the definition of $V^\pi$ and the one-line fact $G_t=R_{t+1}+\gamma G_{t+1}$ from [[#2. Episodes and returns|I-A-01 episodes and returns]]:

$$
V^\pi(s)=\mathbb E_\pi[R_{t+1}+\gamma G_{t+1}\mid S_t=s].
$$

**Step 1: average over the first action.** An average can be worked out case by case and the cases recombined (the **law of total expectation**). Split by the first action $A_t=a$, which the policy picks with probability $\pi(a\mid s)$. What's left in each case is $Q^\pi(s,a)$ by definition:

$$
V^\pi(s)=\sum_a\pi(a\mid s)\,\underbrace{\mathbb E_\pi[R_{t+1}+\gamma G_{t+1}\mid S_t=s,A_t=a]}_{Q^\pi(s,a)}.
$$

**Step 2: average over what the world does next.** Given $(s,a)$, the next state and reward $(s',r)$ happen with probability $p(s',r\mid s,a)$:

$$
Q^\pi(s,a)=\sum_{s',r}p(s',r\mid s,a)\Big[r+\gamma\,\mathbb E_\pi[G_{t+1}\mid S_t=s,A_t=a,R_{t+1}=r,S_{t+1}=s']\Big].
$$

**Step 3: use the Markov property.** Everything after $S_{t+1}=s'$ depends only on $s'$ and on the same policy, not on how you got there. So the inner average is just $V^\pi(s')$:

$$
Q^\pi(s,a)=\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^\pi(s')].
$$

Put step 3 into step 1 and you get the equation for $V^\pi$. Put $V^\pi(s')=\sum_{a'}\pi(a'\mid s')Q^\pi(s',a')$ into step 3 and you get the equation for $Q^\pi$. In words: the value of a state is the reward you expect from one step plus the discounted value of where that step takes you.

### 4.2 Matrix form

When there are only finitely many states, you can write the equations for all states at once with vectors and matrices. Write the policy's expected one-step reward from each state, and its table of chances of moving from each state to each other state (the **transition matrix**), as

$$
r_\pi(s)=\sum_a\pi(a\mid s)\sum_{s',r}p(s',r\mid s,a)\,r,\qquad
P_\pi(s,s')=\sum_a\pi(a\mid s)\sum_rp(s',r\mid s,a).
$$

The Bellman expectation equation for every state at once is then a set of ordinary linear equations, which can be solved directly:

$$
V^\pi=r_\pi+\gamma P_\pi V^\pi
\quad\Longrightarrow\quad
V^\pi=(I-\gamma P_\pi)^{-1}r_\pi.
$$

Each row of $P_\pi$ adds up to one, so for $\gamma<1$ the matrix $I-\gamma P_\pi$ can always be inverted. [[rl-dynamic-programming_en|I-A-02 Dynamic Programming]] uses this notation.

## 5. Bellman optimality equations

The best possible values follow the same pattern, except that the policy's average over actions is replaced by the best action (a maximum):

$$
V^*(s)=\max_a\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^*(s')],
$$

$$
Q^*(s,a)=\sum_{s',r}p(s',r\mid s,a)[r+\gamma\max_{a'}Q^*(s',a')].
$$

### 5.1 Why a maximum appears

An **optimal policy** gets the highest possible value in every state: $V^*(s)=\max_\pi V^\pi(s)$ and $Q^*(s,a)=\max_\pi Q^\pi(s,a)$. Two observations give the equations.

**After the first action.** Steps 2 and 3 of [[#4.1 How the equation follows from the definitions|I-A-01 the derivation]] work whatever the agent does after the first step. Acting in the best way from $S_{t+1}$ on is worth $V^*(s')$:

$$
Q^*(s,a)=\sum_{s',r}p(s',r\mid s,a)[r+\gamma V^*(s')].
$$

**The first action itself.** For any policy, $V^\pi(s)=\sum_a\pi(a\mid s)Q^\pi(s,a)\le\sum_a\pi(a\mid s)Q^*(s,a)\le\max_aQ^*(s,a)$, because an average can never be bigger than its largest part. Always picking the best action, and acting in the best way afterwards, reaches this limit:

$$
V^*(s)=\max_aQ^*(s,a).
$$

Putting each of these into the other gives the two optimality equations above. The argument also tells you how to act once you know $Q^*$: in every state, pick the action with the highest $Q^*$. This **greedy** policy, $\pi^*(s)=\arg\max_aQ^*(s,a)$, is optimal, and it never needs to pick at random.
