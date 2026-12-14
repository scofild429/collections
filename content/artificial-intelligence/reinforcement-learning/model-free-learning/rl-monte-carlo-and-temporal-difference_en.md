---
title: "I.B.01 Monte Carlo and Temporal-Difference Learning"
permalink: ai/reinforcement_learning/rl_monte_carlo_and_temporal_difference_en
---

[[rl-monte-carlo-and-temporal-difference_zh|I.B.01 中文版]] · [[artificial-intelligence/reinforcement-learning/model-free-learning/index|I.B.00 Model-free learning]] · [[artificial-intelligence/reinforcement-learning/index|I.A–B.– Reinforcement Learning]]

Model-free methods estimate values from experience instead of from a model. Monte Carlo (MC) waits for complete returns; temporal-difference (TD) learning bootstraps from its current estimates. This note covers both, the family of action-value updates from Sarsa to Q-learning, and deep Q-learning (DQN). The Bellman equations these methods approximate are in [[rl-mdp-and-bellman-equations_en#4. Bellman expectation equations|I.A.01 Bellman expectation equations]].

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

This is stochastic approximation to the Bellman fixed point. Define the residual $(T_\pi V)(s)-V(s)$, with the expectation conditioned on $S_t=s$ and actions following $\pi$. An update with a plus sign does not guarantee convergence by itself, any more than it would for an arbitrary root-finding problem: the expected update must be stable, and the sampling and step-size assumptions must hold.

Common tabular conditions include adequate visitation and per-state step sizes satisfying $\sum_t\alpha_t=\infty$ and $\sum_t\alpha_t^2<\infty$. A reward sample can itself be noisy; a TD target is not always less noisy, or more accurate on each individual update, than the existing estimate.

## 4. One update rule, five targets

The action-value methods share one update and differ only in the target $y_t$:

$$
Q(S_t,A_t)\leftarrow Q(S_t,A_t)+\alpha_t[y_t-Q(S_t,A_t)].
$$

| Algorithm | Target $y_t$ | Qualification |
|---|---|---|
| Sarsa | $R_{t+1}+\gamma Q(S_{t+1},A_{t+1})$ | On-policy when the next action follows the behavior/target policy |
| Q-learning | $R_{t+1}+\gamma\max_aQ(S_{t+1},a)$ | Off-policy optimality backup |
| Expected Sarsa | $R_{t+1}+\gamma\sum_a\pi(a\mid S_{t+1})Q(S_{t+1},a)$ | Can be on- or off-policy, depending on the policy used in the expectation |
| $n$-step Sarsa | $\sum_{k=0}^{n-1}\gamma^kR_{t+k+1}+\gamma^nQ(S_{t+n},A_{t+n})$ | Truncate at termination and omit the terminal bootstrap |
| Monte Carlo | $G_t$ | No bootstrap; wait for the completed return |

Expected Sarsa removes the variance of sampling the next action, given the next state; it does not remove transition or reward uncertainty. These updates resemble regression against a target, but bootstrapped updates with function approximation are generally **semi-gradients**, not full gradients of the mean squared Bellman residual.

## 5. Deep Q-learning (DQN)

DQN replaces the table with a network $Q_w(s,a)$. For a sample from the replay buffer, using a separate target network $w^-$:

$$
y=R+\gamma(1-d)\max_{a'}Q_{w^-}(S',a'),\qquad
L(w)=\mathbb E[(Q_w(S,A)-\operatorname{stopgrad}(y))^2].
$$

Here $d=1$ means true termination. A time-limit truncation is not automatically terminal; bootstrap from its actual final observation when appropriate.

Sample minibatches from the replay buffer, update the online network, and periodically copy the online weights to the target network. Huber loss is also commonly used. Replay and target networks improve stability; they do not establish general convergence to $Q^*$ with nonlinear approximation. See the [DQN paper](https://www.nature.com/articles/nature14236).
