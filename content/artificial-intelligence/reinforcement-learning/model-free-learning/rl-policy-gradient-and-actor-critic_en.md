---
title: "I.B.02 Policy Gradient and Actor-Critic"
permalink: ai/reinforcement_learning/rl_policy_gradient_and_actor_critic_en
---

[[rl-policy-gradient-and-actor-critic_zh|I.B.02 中文版]] · [[artificial-intelligence/reinforcement-learning/model-free-learning/index|I.B.00 Model-free learning]] · [[artificial-intelligence/reinforcement-learning/index|I.A–B.– Reinforcement Learning]]

Policy-gradient methods adjust a parameterized policy $\pi_\theta$ directly, in the direction that increases expected return, instead of learning values and acting greedily on them. This note covers the objectives, the exact gradient, REINFORCE with a baseline, and actor-critic methods, which learn a value estimate to reduce variance. Value functions and the advantage are defined in [[rl-mdp-and-bellman-equations_en#3. Value functions and advantage|I.A.01 value functions and advantage]]; using these methods to fine-tune language models is covered in [[llm-rl-fine-tuning-with-ppo_en|I.E.01 RL Fine-Tuning of LLMs with PPO]].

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

A complete-episode estimator for the discounted start-state objective is

$$
\hat g=\sum_{t=0}^{T-1}\gamma^t\nabla_\theta\log\pi_\theta(A_t\mid S_t)[G_t-b(S_t)],
\qquad \theta\leftarrow\theta+\alpha\hat g.
$$

Compute all terms at the rollout policy's parameters before the update. A state-only baseline leaves the expected score-function gradient unchanged; suitable baselines can reduce variance, but an arbitrary baseline need not do so. Treat the baseline and the advantage as fixed in the actor update.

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

$\delta_t$ is a **sample advantage estimate**, not the definition of advantage. With the true $V^\pi$, its conditional expectation given $(s,a)$ equals $A^\pi(s,a)$. An approximate critic introduces estimation error.

A basic actor update is proportional to $\delta_t\nabla_\theta\log\pi_\theta(A_t\mid S_t)$, while the critic uses $w\leftarrow w+\alpha_w\delta_t\nabla_wV_w(S_t)$. Include the discounted time or occupancy weighting that the chosen objective requires. Terminal bootstraps are zero.

## 5. Off-policy actor-critic

For a behavior policy $\mu$, the action ratio $\rho_t=\pi_\theta(A_t\mid S_t)/\mu(A_t\mid S_t)$ can correct the **conditional action distribution** if the behavior policy covers the target policy's support. It does not by itself correct a mismatch between the behavior and target **state distributions**. An unbiased gradient of the target objective may require trajectory or state-distribution corrections, or a different objective; off-policy critic learning also needs a suitable algorithm.

## 6. Shared or separate networks

Actor and critic can share a backbone or use separate networks. Shared parameters can cause gradient interference, but catastrophic forgetting is not inevitable. Separate models cost more memory; shared models can still use different learning rates for the heads, different loss weights, or alternating updates. [Phasic Policy Gradient](https://arxiv.org/abs/2009.04416) is one approach to separating the phases of policy and value training, not a proof that sharing always fails.
