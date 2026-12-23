---
title: "I-A-03 Monte Carlo and TD"
permalink: ai/reinforcement_learning/rl_monte_carlo_and_temporal_difference_en
---

[[rl-monte-carlo-and-temporal-difference_zh|I-A-03 中文版]] · [[artificial-intelligence/reinforcement-learning/index|I-A Reinforcement learning]]

Usually you don't know exactly how the world works, so you can't just calculate the values. **Model-free** methods learn them from experience instead. **Monte Carlo** (MC) plays each episode to the end and learns from the total reward it actually got. **Temporal-difference** (TD) learning doesn't wait: after each step, it updates its guess using its own guess for the next state (**bootstrapping**).

This page covers both, shows how each update comes from a Bellman equation, and goes on to the family of methods for action values, from Sarsa to Q-learning and deep Q-learning (DQN). The Bellman equations these methods approximate are in [[rl-mdp-and-bellman-equations_en#4. Bellman expectation equations|I-A-01 Bellman expectation equations]].

## 1. Monte Carlo estimation

Monte Carlo estimates values by averaging the returns of finished episodes, with no model of the world. You could use only the first state of each episode (as the "MC Basic" teaching example does), but that wastes most of the data on purpose. It isn't what MC means in general.

| Choice | Meaning |
|---|---|
| First-visit MC | Learn from the first time each state (or state and action) shows up in an episode |
| Every-visit MC | Learn from every time it shows up |
| Exploring starts | Give every starting state and action a chance to be tried first |
| Epsilon-soft control | Keep trying every action now and then while the policy improves |

First-visit does **not** mean only the first step of the episode. Exploring starts is an assumption about exploring. It's separate from first-visit or every-visit, and doesn't imply every-visit MC.

When averaging, the update at the $n$th visit is:

$$
Q(s,a)\leftarrow Q(s,a)+\frac1n[G_t-Q(s,a)].
$$

This is just a running average, rewritten. By definition $Q^\pi(s,a)=\mathbb E_\pi[G_t\mid S_t=s,A_t=a]$, so the average of returns from separate episodes estimates it. By the **law of large numbers**, that average gets closer and closer to the true value as you collect more returns. Adding the $n$th return $G_n$ to the average $Q_{n-1}$ of the first $n-1$ gives the step-by-step form:

$$
Q_n=\frac1n\sum_{i=1}^nG_i=\frac1n\big[(n-1)Q_{n-1}+G_n\big]=Q_{n-1}+\frac1n(G_n-Q_{n-1}).
$$

You can also use a fixed step size instead of $1/n$. A step size of one simply replaces the estimate with the latest return; that's not the standard MC rule.

## 2. Exploration in Monte Carlo control

If the agent always picks the action that looks best, it never finds out whether another one is better. An **epsilon-soft** policy fixes this: with a small probability $\epsilon$ it picks an action at random, and otherwise it picks the best-looking (greedy) action $a^*$. For a finite set of actions:

$$
\pi(a\mid s)=\frac{\epsilon}{|\mathcal A(s)|}+(1-\epsilon)\mathbf1[a=a^*].
$$

Exploring can't reach states that can't be reached at all. Trying everything, and settling on the right answer, needs assumptions about which states can be reached, how often they're visited, the step sizes and how the policy is updated. A fixed $\epsilon$ above zero keeps exploring forever, so it never becomes fully greedy. **GLIE** schedules (greedy in the limit with infinite exploration) shrink $\epsilon$ over time so that every action is still tried infinitely often, but the policy becomes greedy in the end.

## 3. Temporal-difference prediction

TD prediction learns a **value function**, not a policy. After each step, it compares what it expected with one real reward plus its own estimate for the next state. The difference $\delta_t$ is the **TD error**, and the estimate moves a little ($\alpha_t$ is the step size) in that direction:

$$
\delta_t=R_{t+1}+\gamma V(S_{t+1})-V(S_t),\qquad
V(S_t)\leftarrow V(S_t)+\alpha_t\delta_t.
$$

### 3.1 Where the TD update comes from

TD prediction solves the Bellman expectation equation the way you'd find where a curve crosses zero (a **root**), but using noisy samples instead of exact values. This is called **stochastic approximation**.

**The equation as a root.** $V^\pi$ is the value function for which the gap between the two sides of the Bellman equation, the **Bellman residual**, is zero in every state:

$$
g(V)(s)=\mathbb E_\pi[R_{t+1}+\gamma V(S_{t+1})\mid S_t=s]-V(s)=0.
$$

In operator notation the residual is $(T_\pi V)(s)-V(s)$, with the expectation conditioned on $S_t=s$ and actions following $\pi$.

**The Robbins–Monro method.** To find where $g(\theta)=0$ when you can only see noisy measurements $\tilde g(\theta)$ that are right on average ($\mathbb E[\tilde g(\theta)]=g(\theta)$), repeat

$$
\theta_{k+1}=\theta_k+\alpha_k\tilde g(\theta_k).
$$

Here the residual at $s$ goes down as $V(s)$ goes up (with $\gamma<1$, the $-V(s)$ term wins). So a value that's too high gives a negative residual on average, and the step lowers it. A value that's too low gets raised.

**One sample instead of the average.** Without a model, you can't compute the average. But one real step $(S_t,R_{t+1},S_{t+1})$ gives a sample of the residual at $S_t$ that's right on average (**unbiased**) for the current $V$:

$$
\tilde g(V)(S_t)=R_{t+1}+\gamma V(S_{t+1})-V(S_t)=\delta_t.
$$

Putting this sample into the Robbins–Monro step gives exactly the TD update $V(S_t)\leftarrow V(S_t)+\alpha_t\delta_t$. The sampled part, $R_{t+1}+\gamma V(S_{t+1})$, is the **TD target**: one real reward plus the current guess for the rest. Monte Carlo fits the same pattern, for the equation $V^\pi(s)=\mathbb E_\pi[G_t\mid S_t=s]$ with the sample $G_t-V(S_t)$. It needs no guess of its own, but it has to wait for the episode to end.

### 3.2 What convergence requires

The derivation tells you what the update looks like. It doesn't promise that it settles on the right answer, just as stepping towards a root doesn't always find one. The average update has to be stable, and the assumptions about sampling and step sizes have to hold.

With one value per state (a **table**), the usual conditions are: every state is visited often enough, and each state's step sizes satisfy $\sum_t\alpha_t=\infty$ and $\sum_t\alpha_t^2<\infty$. These are the **Robbins–Monro conditions**. The steps add up to enough to get anywhere from any start, yet shrink fast enough for the noise to average out. $\alpha_t=1/t$ meets both. A reward can itself be noisy, so a single TD target isn't always less noisy or more accurate than the estimate it updates.

## 4. One update rule, five targets

The methods for action values all use the same update. They differ only in the **target** $y_t$ they move towards:

$$
Q(S_t,A_t)\leftarrow Q(S_t,A_t)+\alpha_t[y_t-Q(S_t,A_t)].
$$

| Algorithm | Target $y_t$ | Equation it samples | Qualification |
|---|---|---|---|
| Sarsa | $R_{t+1}+\gamma Q(S_{t+1},A_{t+1})$ | Bellman expectation for $Q^\pi$ | **On-policy** (learns about the policy it follows) when the next action comes from that same policy |
| Q-learning | $R_{t+1}+\gamma\max_aQ(S_{t+1},a)$ | Bellman optimality for $Q^*$ | **Off-policy**: learns about the best policy while following another |
| Expected Sarsa | $R_{t+1}+\gamma\sum_a\pi(a\mid S_{t+1})Q(S_{t+1},a)$ | Bellman expectation for $Q^\pi$, averaging exactly over the next action | On- or off-policy, depending on which policy is used in the average |
| $n$-step Sarsa | $\sum_{k=0}^{n-1}\gamma^kR_{t+k+1}+\gamma^nQ(S_{t+n},A_{t+n})$ | $n$-step Bellman expectation for $Q^\pi$ | Stop at the end of the episode, and leave out the final guess there |
| Monte Carlo | $G_t$ | Definition of $Q^\pi$ as an expected return | No guessing; wait for the full return |

Expected Sarsa removes the randomness from picking the next action, once the next state is known. It doesn't remove the randomness of the next state or the reward. These updates look like fitting a value to a target, but when the target contains the model's own guess and the values come from a function (such as a network) rather than a table, they're usually **semi-gradients**, not the full gradient of the squared Bellman residual.

### 4.1 Where the targets come from

Each target is one sample of the right-hand side of a Bellman equation from [[rl-mdp-and-bellman-equations_en#4.1 How the equation follows from the definitions|I-A-01 the derivation]]. Written as an average over one step, the equation for $Q^\pi$ is

$$
Q^\pi(s,a)=\mathbb E_\pi[R_{t+1}+\gamma Q^\pi(S_{t+1},A_{t+1})\mid S_t=s,A_t=a].
$$

Sarsa replaces the average with what actually happened, $(R_{t+1},S_{t+1},A_{t+1})$. Expected Sarsa only uses the observed $(R_{t+1},S_{t+1})$ and averages over $A_{t+1}$ exactly. Q-learning samples the optimality equation $Q^*(s,a)=\mathbb E[R_{t+1}+\gamma\max_{a'}Q^*(S_{t+1},a')\mid S_t=s,A_t=a]$. That equation doesn't involve the action the agent actually takes next, which is why Q-learning is off-policy.

Putting the equation into itself $n-1$ times gives the $n$-step form

$$
Q^\pi(s,a)=\mathbb E_\pi\Big[\sum_{k=0}^{n-1}\gamma^kR_{t+k+1}+\gamma^nQ^\pi(S_{t+n},A_{t+n})\,\Big|\,S_t=s,A_t=a\Big].
$$

Letting $n$ run to the end of the episode leaves the Monte Carlo target $G_t$. A larger $n$ uses more real rewards and less of the current guess. That means less error carried over from the guess (**bias**), but more randomness from the samples (**variance**).

**The update as a fitting step.** For a fixed target $y_t$, the loss $\tfrac12(y_t-Q)^2$ has the derivative $-(y_t-Q)$ with respect to $Q$. So a gradient step of size $\alpha_t$ is exactly the shared update above. The target is treated as a constant, even though it contains the current guess. That's what makes these updates semi-gradients.

## 5. Deep Q-learning (DQN)

A table with one entry per state and action is hopeless for big problems such as video games, which have more screen images than anyone could list. **DQN** replaces the table with a neural network $Q_w(s,a)$ that estimates the values. It stores past steps in a **replay buffer** and learns from random samples of it. It also keeps a separate, slowly updated copy of the network, the **target network** $w^-$, to compute the targets:

$$
y=R+\gamma(1-d)\max_{a'}Q_{w^-}(S',a'),\qquad
L(w)=\mathbb E[(Q_w(S,A)-\operatorname{stopgrad}(y))^2].
$$

Here $d=1$ means the episode really ended. Stopping because of a time limit isn't automatically a real end; where it makes sense, use the guess for the last state you actually saw.

The loss carries the table update over to a network. With the target $y$ held fixed, a gradient step on $\tfrac12(Q_w(S,A)-y)^2$ is

$$
w\leftarrow w+\alpha\,[y-Q_w(S,A)]\,\nabla_wQ_w(S,A).
$$

If $Q_w$ were a table with one number per pair $(s,a)$, the gradient would be 1 for the entry $(S,A)$ and 0 everywhere else, and the step would be exactly the Q-learning update from §4. The target network keeps $y$ fixed between copies, so the target doesn't move with every step.

In practice: take small random batches from the replay buffer, update the main (online) network, and every so often copy its weights to the target network. The **Huber loss**, which punishes big errors less harshly, is also often used instead of the square. The replay buffer and the target network make training more stable, but they don't guarantee that a neural network ends up at $Q^*$. See the [DQN paper](https://www.nature.com/articles/nature14236).
