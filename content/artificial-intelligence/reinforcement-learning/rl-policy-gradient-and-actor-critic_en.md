---
title: "I-A-04 Policy Gradients"
permalink: ai/reinforcement_learning/rl_policy_gradient_and_actor_critic_en
---

[[rl-policy-gradient-and-actor-critic_zh|I-A-04 中文版]] · [[artificial-intelligence/reinforcement-learning/index|I-A Reinforcement learning]]

Policy-gradient methods adjust a parameterized policy $\pi_\theta$ directly, in the direction that increases expected return, instead of learning values and acting greedily on them. This note covers the objectives, the exact gradient and how it follows from trajectory probabilities, REINFORCE with a baseline, and actor-critic methods, which learn a value estimate to reduce variance. Value functions and the advantage are defined in [[rl-mdp-and-bellman-equations_en#3. Value functions and advantage|I-A-01 value functions and advantage]]; using these methods to fine-tune language models is covered in [[llm-rl-fine-tuning-with-ppo_en|I-B-08 RL Fine-Tuning of LLMs with PPO]].

## 1. Discounted and average-reward objectives

For a fixed starting distribution $\rho_0$:

$$
J(\theta)=\mathbb E_{S_0\sim\rho_0}[V^{\pi_\theta}(S_0)]
=\mathbb E_{\pi_\theta}\left[\sum_{t\ge0}\gamma^tR_{t+1}\right].
$$

This is a discounted value weighted by the starting distribution, not necessarily a stationary average reward. Under suitable ergodicity assumptions, the separate average-reward objective is

$$
\bar r_\pi=\sum_s d_\pi(s)r_\pi(s)
=\lim_{T\to\infty}\frac1T\mathbb E_\pi\left[\sum_{t=0}^{T-1}R_{t+1}\right].
$$

Average-reward policy-gradient results use differential value functions; do not silently substitute the discounted $Q^\pi$.

## 2. Occupancy measure and the exact gradient

Let the **unnormalized** discounted occupancy be

$$
\eta_\pi(s)=\sum_{t\ge0}\gamma^t\Pr_\pi(S_t=s\mid S_0\sim\rho_0).
$$

Then

$$
\nabla_\theta J=\sum_s\eta_\pi(s)\sum_a\nabla_\theta\pi_\theta(a\mid s)Q^\pi(s,a).
$$

For $d_\pi^\gamma=(1-\gamma)\eta_\pi$ and $\gamma<1$:

$$
\nabla_\theta J=\frac1{1-\gamma}\mathbb E_{S\sim d_\pi^\gamma,A\sim\pi}
[\nabla_\theta\log\pi_\theta(A\mid S)Q^\pi(S,A)].
$$

The policy-gradient theorem accounts for how the occupancy depends on $\theta$; it does not become approximate merely because no explicit $\nabla d_\pi$ term appears. The constant changes if a normalized objective is used. Sampling states with another weighting can change the objective or the estimator.

## 3. REINFORCE and the log-derivative trick

For $\pi_\theta(a\mid s)>0$,

$$
\nabla\log\pi_\theta(a\mid s)=\frac{\nabla\pi_\theta(a\mid s)}{\pi_\theta(a\mid s)}.
$$

### 3.1 From the objective to the estimator

Write the objective as an expectation over trajectories $\tau=(S_0,A_0,R_1,\ldots,S_T)$ with the probability

$$
P_\theta(\tau)=\rho_0(S_0)\prod_{t=0}^{T-1}\pi_\theta(A_t\mid S_t)\,p(S_{t+1},R_{t+1}\mid S_t,A_t),
\qquad J(\theta)=\sum_\tau P_\theta(\tau)R(\tau),
$$

where $R(\tau)=\sum_{t=0}^{T-1}\gamma^tR_{t+1}$.

**Move the gradient onto the probability.** The reward of a fixed trajectory does not depend on $\theta$. Applying the log-derivative trick to $P_\theta(\tau)$ turns the sum back into an expectation, which sampled episodes can estimate:

$$
\nabla_\theta J=\sum_\tau\nabla_\theta P_\theta(\tau)R(\tau)
=\sum_\tau P_\theta(\tau)\nabla_\theta\log P_\theta(\tau)R(\tau)
=\mathbb E_\tau[\nabla_\theta\log P_\theta(\tau)R(\tau)].
$$

**Only the policy depends on $\theta$.** The logarithm turns the product into a sum, and the start distribution and the dynamics drop out of the gradient. No model of the environment is needed:

$$
\nabla_\theta\log P_\theta(\tau)=\sum_{t=0}^{T-1}\nabla_\theta\log\pi_\theta(A_t\mid S_t).
$$

**An action cannot change earlier rewards.** Rewards received before $A_t$ are already fixed when $A_t$ is drawn, and $\mathbb E_{A\sim\pi_\theta(\cdot\mid s)}[\nabla_\theta\log\pi_\theta(A\mid s)]=0$ (§3.2), so their products with $\nabla_\theta\log\pi_\theta(A_t\mid S_t)$ average to zero. Only the rewards from time $t$ on remain, $\sum_{k\ge t}\gamma^kR_{k+1}=\gamma^tG_t$:

$$
\nabla_\theta J=\mathbb E\Big[\sum_{t=0}^{T-1}\gamma^tG_t\,\nabla_\theta\log\pi_\theta(A_t\mid S_t)\Big].
$$

Since $\mathbb E[G_t\mid S_t,A_t]=Q^\pi(S_t,A_t)$, this is the theorem of §2, written as a sum over time steps instead of over the occupancy measure.

### 3.2 Why a baseline leaves the gradient unchanged

For any function $b(s)$ of the state alone, the probabilities of all actions sum to one, so their gradients sum to zero:

$$
\mathbb E_{A\sim\pi_\theta(\cdot\mid s)}[\nabla_\theta\log\pi_\theta(A\mid s)\,b(s)]
=b(s)\sum_a\nabla_\theta\pi_\theta(a\mid s)
=b(s)\,\nabla_\theta\sum_a\pi_\theta(a\mid s)=b(s)\,\nabla_\theta1=0.
$$

$G_t$ can therefore be replaced by $G_t-b(S_t)$ without changing the expected gradient. With $b=V^\pi$, the weight estimates the advantage $Q^\pi-V^\pi$: actions better than the state's average are pushed up and worse ones down. The part of the return that does not depend on the action is subtracted, which often reduces variance.

### 3.3 The REINFORCE update

A complete-episode estimator for the discounted start-state objective is

$$
\hat g=\sum_{t=0}^{T-1}\gamma^t\nabla_\theta\log\pi_\theta(A_t\mid S_t)[G_t-b(S_t)],
\qquad \theta\leftarrow\theta+\alpha\hat g.
$$

Compute all terms at the rollout policy's parameters before the update. A state-only baseline leaves the expected score-function gradient unchanged; suitable baselines can reduce variance, but an arbitrary baseline need not do so. Treat the baseline and the advantage as fixed in the actor update.

Writing out the log-derivative shows how one step treats the sampled action:

$$
\theta\leftarrow\theta+\alpha\,\beta_t\,\nabla_\theta\pi_\theta(A_t\mid S_t),\qquad
\beta_t=\frac{\gamma^t[G_t-b(S_t)]}{\pi_\theta(A_t\mid S_t)}.
$$

The step follows the direction that raises the probability of the sampled action when $\beta_t>0$ and lowers it when $\beta_t<0$. The division by $\pi_\theta(A_t\mid S_t)$ compensates for how often an action is sampled: a frequent action receives many small steps, a rare one few larger steps, so no action is favored merely because it is drawn often.

A positive advantage locally encourages a sampled action; a negative advantage discourages it. This is not a guarantee about finite steps, about overall reward improvement, or about the probabilities at other states under shared parameters.

## 4. Actor-critic

The **actor** is the policy; the **critic** estimates value.

```mermaid
flowchart LR
    Actor["Actor: policy"] -->|"action"| Env["Environment"]
    Env -->|"reward, next state"| Critic["Critic: value estimate"]
    Critic -->|"TD error"| Actor
```

A Q-critic can use a Sarsa-style semi-gradient update:

$$
\delta_t^Q=R_{t+1}+\gamma Q_w(S_{t+1},A_{t+1})-Q_w(S_t,A_t),
\qquad w\leftarrow w+\alpha_w\delta_t^Q\nabla_wQ_w(S_t,A_t).
$$

For a state-value critic, define

$$
A^\pi(s,a)=Q^\pi(s,a)-V^\pi(s),\qquad
\delta_t=R_{t+1}+\gamma V_w(S_{t+1})-V_w(S_t).
$$

$\delta_t$ is a **sample advantage estimate**, not the definition of advantage. With the true $V^\pi$, its conditional expectation given $(s,a)$ equals $A^\pi(s,a)$, because the first two terms average to $Q^\pi(s,a)$ by step 3 of [[rl-mdp-and-bellman-equations_en#4.1 How the equation follows from the definitions|I-A-01 the Bellman derivation]]:

$$
\mathbb E[R_{t+1}+\gamma V^\pi(S_{t+1})\mid S_t=s,A_t=a]-V^\pi(s)=Q^\pi(s,a)-V^\pi(s)=A^\pi(s,a).
$$

The actor can therefore use the critic's one-step TD error in place of $G_t-b(S_t)$ from §3.2: the same advantage weight, available after one step instead of at the end of the episode. An approximate critic introduces estimation error.

A basic actor update is proportional to $\delta_t\nabla_\theta\log\pi_\theta(A_t\mid S_t)$, while the critic uses $w\leftarrow w+\alpha_w\delta_t\nabla_wV_w(S_t)$. Include the discounted time or occupancy weighting that the chosen objective requires. Terminal bootstraps are zero.

## 5. Off-policy actor-critic

For a behavior policy $\mu$, the action ratio $\rho_t=\pi_\theta(A_t\mid S_t)/\mu(A_t\mid S_t)$ can correct the **conditional action distribution** if the behavior policy covers the target policy's support. This is importance sampling: if $\mu(a\mid s)>0$ wherever $\pi_\theta(a\mid s)>0$, then for any function $f$ of the action

$$
\mathbb E_{A\sim\pi_\theta(\cdot\mid s)}[f(A)]=\sum_a\mu(a\mid s)\frac{\pi_\theta(a\mid s)}{\mu(a\mid s)}f(a)=\mathbb E_{A\sim\mu(\cdot\mid s)}[\rho\,f(A)].
$$

With $f=\delta\,\nabla_\theta\log\pi_\theta$, the weighted actor step is $\rho_t\delta_t\nabla_\theta\log\pi_\theta(A_t\mid S_t)=\delta_t\nabla_\theta\pi_\theta(A_t\mid S_t)/\mu(A_t\mid S_t)$.

The ratio does not by itself correct a mismatch between the behavior and target **state distributions**. An unbiased gradient of the target objective may require trajectory or state-distribution corrections, or a different objective; off-policy critic learning also needs a suitable algorithm.

## 6. Shared or separate networks

Actor and critic can share a backbone or use separate networks. Shared parameters can cause gradient interference, but catastrophic forgetting is not inevitable. Separate models cost more memory; shared models can still use different learning rates for the heads, different loss weights, or alternating updates. [Phasic Policy Gradient](https://arxiv.org/abs/2009.04416) is one approach to separating the phases of policy and value training, not a proof that sharing always fails.
