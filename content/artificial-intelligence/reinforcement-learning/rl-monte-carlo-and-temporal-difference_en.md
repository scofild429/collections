---
title: "I-A-03 Monte Carlo and TD"
permalink: ai/reinforcement_learning/rl_monte_carlo_and_temporal_difference_en
---

[[rl-monte-carlo-and-temporal-difference_zh|I-A-03 中文版]] · [[artificial-intelligence/reinforcement-learning/index|I-A Reinforcement learning]]

Model-free methods estimate values from experience instead of from a model. Monte Carlo (MC) waits for complete returns; temporal-difference (TD) learning bootstraps from its current estimates. This note covers both, shows how each update follows from a Bellman equation, and continues with the family of action-value updates from Sarsa to Q-learning and deep Q-learning (DQN). The Bellman equations these methods approximate are in [[rl-mdp-and-bellman-equations_en#4. Bellman expectation equations|I-A-01 Bellman expectation equations]].

## 1. Monte Carlo estimation

Monte Carlo estimates values from completed returns, without a transition model. An estimator that uses only the initial state of each episode (as in the "MC Basic" teaching example) is possible but deliberately inefficient; it is not the general definition of MC.

| Choice | Meaning |
|---|---|
| First-visit MC | Update from the first occurrence of each state or state-action pair in an episode |
| Every-visit MC | Update from every occurrence |
| Exploring starts | Give each relevant starting state-action pair nonzero probability |
| Epsilon-soft control | Maintain action exploration while improving a policy |

First-visit does **not** mean only the episode's initial step. Exploring starts is an exploration assumption, independent of first- or every-visit estimation; it does not imply every-visit MC.

For sample averaging at the $n$th visit:

$$
Q(s,a)\leftarrow Q(s,a)+\frac1n[G_t-Q(s,a)].
$$

This is the running mean, rewritten. By definition $Q^\pi(s,a)=\mathbb E_\pi[G_t\mid S_t=s,A_t=a]$, so the average of returns from independent episodes estimates it and, by the law of large numbers, converges to it as the number of returns grows. Adding the $n$th return $G_n$ to the mean $Q_{n-1}$ of the first $n-1$ gives the incremental form:

$$
Q_n=\frac1n\sum_{i=1}^nG_i=\frac1n\big[(n-1)Q_{n-1}+G_n\big]=Q_{n-1}+\frac1n(G_n-Q_{n-1}).
$$

Constant-step updates also exist. Setting the step size to one overwrites the estimate with the latest return; it is not the defining MC rule.

## 2. Exploration in Monte Carlo control

For a finite action set with one chosen greedy action $a^*$, an epsilon-soft policy is

$$
\pi(a\mid s)=\frac{\epsilon}{|\mathcal A(s)|}+(1-\epsilon)\mathbf1[a=a^*].
$$

Exploration cannot reach unreachable states. Coverage and convergence require assumptions about reachability, visitation, step sizes and policy updates. A fixed positive $\epsilon$ maintains exploration but does not converge to a fully greedy policy; GLIE schedules (greedy in the limit with infinite exploration) aim for infinite exploration while becoming greedy in the limit.

## 3. Temporal-difference prediction

TD prediction learns a **value function**, not directly a policy. It bootstraps from the current estimate:

$$
\delta_t=R_{t+1}+\gamma V(S_{t+1})-V(S_t),\qquad
V(S_t)\leftarrow V(S_t)+\alpha_t\delta_t.
$$

### 3.1 Where the TD update comes from

TD prediction is stochastic approximation to the Bellman fixed point: it solves the Bellman expectation equation as a root-finding problem from noisy samples.

**The equation as a root.** $V^\pi$ is the value function whose Bellman residual vanishes in every state:

$$
g(V)(s)=\mathbb E_\pi[R_{t+1}+\gamma V(S_{t+1})\mid S_t=s]-V(s)=0.
$$

In operator notation the residual is $(T_\pi V)(s)-V(s)$, with the expectation conditioned on $S_t=s$ and actions following $\pi$.

**The Robbins–Monro method.** To find a root of $g(\theta)=0$ when only noisy observations $\tilde g(\theta)$ with $\mathbb E[\tilde g(\theta)]=g(\theta)$ are available, iterate

$$
\theta_{k+1}=\theta_k+\alpha_k\tilde g(\theta_k).
$$

Here the residual at $s$ falls as $V(s)$ rises (with $\gamma<1$, the $-V(s)$ term dominates). A value above the root therefore gives a negative residual on average and the step lowers it; a value below the root is raised.

**One sample instead of the expectation.** Without a model the expectation cannot be computed, but one observed transition $(S_t,R_{t+1},S_{t+1})$ gives an unbiased sample of the residual at $S_t$ for the current $V$:

$$
\tilde g(V)(S_t)=R_{t+1}+\gamma V(S_{t+1})-V(S_t)=\delta_t.
$$

Substituting this sample into the Robbins–Monro step gives exactly the TD update $V(S_t)\leftarrow V(S_t)+\alpha_t\delta_t$. Its sampled part $R_{t+1}+\gamma V(S_{t+1})$ is the **TD target**: one real reward plus the current estimate for the rest of the return. Monte Carlo fits the same pattern for the equation $V^\pi(s)=\mathbb E_\pi[G_t\mid S_t=s]$ with the sample $G_t-V(S_t)$: it needs no bootstrap but must wait for the end of the episode.

### 3.2 What convergence requires

The derivation gives the form of the update, not a guarantee. An update with a plus sign does not guarantee convergence by itself, any more than it would for an arbitrary root-finding problem: the expected update must be stable, and the sampling and step-size assumptions must hold.

Common tabular conditions include adequate visitation and per-state step sizes satisfying $\sum_t\alpha_t=\infty$ and $\sum_t\alpha_t^2<\infty$. These are the Robbins–Monro conditions: the steps are large enough in total to reach the root from any start, and small enough that the noise averages out; $\alpha_t=1/t$ satisfies both. A reward sample can itself be noisy; a TD target is not always less noisy, or more accurate on each individual update, than the existing estimate.

## 4. One update rule, five targets

The action-value methods share one update and differ only in the target $y_t$:

$$
Q(S_t,A_t)\leftarrow Q(S_t,A_t)+\alpha_t[y_t-Q(S_t,A_t)].
$$

| Algorithm | Target $y_t$ | Equation it samples | Qualification |
|---|---|---|---|
| Sarsa | $R_{t+1}+\gamma Q(S_{t+1},A_{t+1})$ | Bellman expectation for $Q^\pi$ | On-policy when the next action follows the behavior/target policy |
| Q-learning | $R_{t+1}+\gamma\max_aQ(S_{t+1},a)$ | Bellman optimality for $Q^*$ | Off-policy optimality backup |
| Expected Sarsa | $R_{t+1}+\gamma\sum_a\pi(a\mid S_{t+1})Q(S_{t+1},a)$ | Bellman expectation for $Q^\pi$, next action averaged exactly | Can be on- or off-policy, depending on the policy used in the expectation |
| $n$-step Sarsa | $\sum_{k=0}^{n-1}\gamma^kR_{t+k+1}+\gamma^nQ(S_{t+n},A_{t+n})$ | $n$-step Bellman expectation for $Q^\pi$ | Truncate at termination and omit the terminal bootstrap |
| Monte Carlo | $G_t$ | Definition of $Q^\pi$ as an expected return | No bootstrap; wait for the completed return |

Expected Sarsa removes the variance of sampling the next action, given the next state; it does not remove transition or reward uncertainty. These updates resemble regression against a target, but bootstrapped updates with function approximation are generally **semi-gradients**, not full gradients of the mean squared Bellman residual.

### 4.1 Where the targets come from

Each target is one sample of the right-hand side of a Bellman equation from [[rl-mdp-and-bellman-equations_en#4.1 How the equation follows from the definitions|I-A-01 the derivation]]. Written as an expectation over one step, the equation for $Q^\pi$ is

$$
Q^\pi(s,a)=\mathbb E_\pi[R_{t+1}+\gamma Q^\pi(S_{t+1},A_{t+1})\mid S_t=s,A_t=a].
$$

Sarsa replaces the expectation by the observed $(R_{t+1},S_{t+1},A_{t+1})$. Expected Sarsa samples only $(R_{t+1},S_{t+1})$ and averages over $A_{t+1}$ exactly. Q-learning samples the optimality equation $Q^*(s,a)=\mathbb E[R_{t+1}+\gamma\max_{a'}Q^*(S_{t+1},a')\mid S_t=s,A_t=a]$, which does not involve the action actually taken next; that is why Q-learning is off-policy.

Substituting the equation into itself $n-1$ times gives the $n$-step form

$$
Q^\pi(s,a)=\mathbb E_\pi\Big[\sum_{k=0}^{n-1}\gamma^kR_{t+k+1}+\gamma^nQ^\pi(S_{t+n},A_{t+n})\,\Big|\,S_t=s,A_t=a\Big].
$$

Letting $n$ run to the end of the episode leaves the Monte Carlo target $G_t$. A larger $n$ uses more real rewards and less of the current estimate: less bias from the estimate, more variance from the samples.

**The update as a regression step.** For a fixed target $y_t$, the loss $\tfrac12(y_t-Q)^2$ has the derivative $-(y_t-Q)$ with respect to $Q$, so a gradient step of size $\alpha_t$ is exactly the shared update rule above. The target is treated as a constant even though it contains the estimate; this is what makes bootstrapped updates semi-gradients.

## 5. Deep Q-learning (DQN)

DQN replaces the table with a network $Q_w(s,a)$. For a sample from the replay buffer, using a separate target network $w^-$:

$$
y=R+\gamma(1-d)\max_{a'}Q_{w^-}(S',a'),\qquad
L(w)=\mathbb E[(Q_w(S,A)-\operatorname{stopgrad}(y))^2].
$$

Here $d=1$ means true termination. A time-limit truncation is not automatically terminal; bootstrap from its actual final observation when appropriate.

The loss carries the tabular update over to a network. With the target $y$ held fixed, a gradient step on $\tfrac12(Q_w(S,A)-y)^2$ is

$$
w\leftarrow w+\alpha\,[y-Q_w(S,A)]\,\nabla_wQ_w(S,A).
$$

If $Q_w$ is a table with one parameter per pair $(s,a)$, the gradient is 1 for the entry $(S,A)$ and 0 elsewhere, and the step becomes the Q-learning update of §4. The target network keeps $y$ fixed between copies, so the regression target does not move with every step.

Sample minibatches from the replay buffer, update the online network, and periodically copy the online weights to the target network. Huber loss is also commonly used. Replay and target networks improve stability; they do not establish general convergence to $Q^*$ with nonlinear approximation. See the [DQN paper](https://www.nature.com/articles/nature14236).
