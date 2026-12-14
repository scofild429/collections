---
title: "I-B-08 PPO Fine-Tuning"
permalink: ai/llm_training/llm_rl_fine_tuning_with_ppo_en
---

[[llm-rl-fine-tuning-with-ppo_zh|I-B-08 中文版]] · [[artificial-intelligence/llm-training/index|I-B LLM training]] · [[llm-training-overview_en|I-B-01 LLM Training Overview]]

Reinforcement learning can fine-tune a language model by treating each generated token as an action and scoring the response with a reward. This note sets up that view, the advantage estimates (GAE) and critic targets, the path from vanilla policy gradient through TRPO to PPO, one complete PPO rollout and update, and PyTorch functions for the loss. The general RL background is in [[rl-policy-gradient-and-actor-critic_en|I-A-04 Policy Gradient and Actor-Critic]]; [[llm-grpo_en|I-B-09 GRPO]] removes the critic, and [[llm-dpo_en|I-B-10 DPO]] learns from preference pairs without RL.

## 1. Tokens as actions

For prompt $x$ and response tokens $y_0,\ldots,y_{T-1}$, the state is $s_t=(x,y_{<t})$, the action is $a_t=y_t$, and the next state appends that token. Termination may be EOS; an imposed generation limit needs an explicit terminal or truncation convention.

With an initial distribution and dynamics that do not depend on $\theta$, a trajectory $\tau=(s_0,a_0,\ldots,s_{T-1},a_{T-1},s_T)$ has the probability

$$
P_\theta(\tau)=\rho_0(s_0)\prod_{t=0}^{T-1}\pi_\theta(a_t\mid s_t)p(s_{t+1}\mid s_t,a_t),
$$

and

$$
J(\theta)=\mathbb E_{\tau\sim\pi_\theta}[R(\tau)],\qquad
\nabla_\theta\log P_\theta(\tau)=\sum_{t=0}^{T-1}\nabla_\theta\log\pi_\theta(a_t\mid s_t).
$$

Here $T$ is the number of actions in the trajectory, not the number of possible actions. Thus $\nabla_\theta\mathbb E[R(\tau)]=\mathbb E[R(\tau)\nabla_\theta\log P_\theta(\tau)]$ for a trajectory reward that does not depend on the parameters; [[rl-policy-gradient-and-actor-critic_en#3.1 From the objective to the estimator|I-A-04 the derivation]] shows each step. If a reward term depends explicitly on $\theta$, its derivative needs separate treatment. For finite language-model responses, $\gamma=1$ is a common convention, not a universal rule.

## 2. Advantage estimates and GAE

The value $V$, the action value $Q$ and the advantage $A=Q-V$ are defined in [[rl-mdp-and-bellman-equations_en#3. Value functions and advantage|I-A-01 value functions and advantage]]. Below, $r_{t+1}$ is the reward that follows action $a_t$; some texts write the same reward as $r_t$.

For $n$ steps before termination, with terminal value $V=0$:

$$
\hat A_t^{(n)}=\sum_{k=0}^{n-1}\gamma^k r_{t+k+1}+\gamma^nV_{\rm old}(s_{t+n})-V_{\rm old}(s_t)
=\sum_{k=0}^{n-1}\gamma^k\delta_{t+k},
$$

where $\delta_t=r_{t+1}+\gamma V_{\rm old}(s_{t+1})-V_{\rm old}(s_t)$. The estimate sums **rewards** along the intermediate steps and bootstraps once at the end; the intermediate terms are not a sum of successive value estimates. For a rollout of length $T$, generalized advantage estimation (GAE) is

$$
\hat A_t^{\rm GAE}=\sum_{l=0}^{T-t-1}(\gamma\lambda)^l\delta_{t+l},
\qquad \hat G_t=\hat A_t^{\rm GAE}+V_{\rm old}(s_t).
$$

Use a zero bootstrap at true terminal states and the appropriate estimated continuation value at nonterminal truncations. The infinite weighted-$n$-step expression uses the weights $(1-\lambda)\lambda^{n-1}$; a finite mixture needs the final residual weight, not simply a truncated geometric series. GAE does not inherently require a learned reward model: the rewards can also come from rules or verifiers. See [GAE](https://arxiv.org/html/1506.02438v6).

## 3. Critic targets

The **critic** predicts returns. Its regression uses the frozen target $\hat G_t$ from section 2:

$$
L_V(\psi)=\mathbb E_t[(V_\psi(s_t)-\operatorname{stopgrad}(\hat G_t))^2].
$$

The target must stay fixed during this update. Writing $(V_\psi-(\hat A+V_\psi))^2$ without detaching puts the same differentiable $V_\psi$ on both sides: the value prediction cancels, and the gradient is wrong.

## 4. From VPG to TRPO to PPO

### 4.1 Vanilla policy gradient (VPG)

For an undiscounted finite episode, an advantage-based estimator is

$$
\hat g=\sum_{t=0}^{T-1}\nabla_\theta\log\pi_\theta(a_t\mid s_t)\hat A_t.
$$

VPG maximizes this sampled log-probability objective, weighted by fixed advantages. For a discounted start-state objective, the corresponding trajectory expression includes an outer $\gamma^t$ factor ([[rl-policy-gradient-and-actor-critic_en#3. REINFORCE and the log-derivative trick|I-A-04 REINFORCE]]). A state-dependent baseline can reduce variance without biasing the exact policy gradient; approximate advantage estimates can introduce bias. The advantage is treated as a fixed target during the actor update. Step size and estimation noise affect stability.

### 4.2 TRPO

With data from $\pi_{\rm old}$, define the ratio $\rho_t(\theta)=\pi_\theta(a_t\mid s_t)/\pi_{\rm old}(a_t\mid s_t)$. TRPO optimizes a local importance-ratio surrogate under an average KL constraint:

$$
\max_\theta\;\mathbb E_{t\sim\pi_{\rm old}}[\rho_t(\theta)\hat A_t],
\qquad\text{subject to }\mathbb E_t[D_{KL}(\pi_{\rm old}(\cdot\mid s_t)\|\pi_\theta(\cdot\mid s_t))]\le\delta.
$$

This uses sampled states of the old policy and an approximate optimization procedure. The action ratio does not exactly transform the old state distribution into the new one, and the practical average-KL constraint is not an unconditional guarantee of monotonic improvement. Practical TRPO approximates its theoretical trust-region update, and the action ratio alone does not justify arbitrary reuse of old data. See [TRPO](https://arxiv.org/abs/1502.05477).

### 4.3 PPO

PPO's clipped policy objective is

$$
L^{\rm CLIP}=\mathbb E_t[\min(\rho_t\hat A_t,\operatorname{clip}(\rho_t,1-\epsilon,1+\epsilon)\hat A_t)].
$$

The **actor** minimizes $\mathcal L_{actor}=-L^{\rm CLIP}$. The full loss adds the weighted critic loss from section 3 and, optionally, a negative entropy bonus. Clipping limits the incentive of the surrogate; it is **not** a hard bound on every probability ratio or KL divergence, and not a guarantee of monotonic improvement. $\epsilon$ is a tuned hyperparameter. PPO is a widely used method, not the sole standard for LLM alignment. See [PPO](https://arxiv.org/abs/1707.06347).

## 5. One PPO rollout and update

Keep these models and concepts distinct:

| Component | Role |
|---|---|
| Current actor | Policy being optimized |
| Old policy | Policy that generated this rollout; store its token log-probabilities |
| Reference policy | Usually a fixed anchor for regularization, distinct from the old policy |
| Reward source | Learned reward model, verifier or rule-based score |
| Critic | Expected future shaped return from each prefix, not simply the next token's reward |

For the log-probabilities $\ell_t^{\rm old}$ and $\ell_t^{\rm ref}$ of the sampled actions, one convention for shaping the rewards during the rollout is

$$
\tilde r_{t+1}=r_{t+1}-\beta(\ell_t^{\rm old}-\ell_t^{\rm ref}).
$$

The sampled log-ratio can be negative; its expectation over the old policy's actions is $D_{KL}(\pi_{\rm old}\|\pi_{\rm ref})$ at that state. A scalar outcome score goes at the last valid response token, not at every token.

```mermaid
flowchart TD
    Prompt[Prompt] --> Rollout[Old policy samples response]
    Rollout --> Stored[Store tokens and old action log-probabilities]
    Rollout --> Reward[Reward score]
    Rollout --> Reference[Reference action log-probabilities]
    Rollout --> Critic[Old value estimates]
    Stored --> Shaped[Shaped per-token rewards]
    Reward --> Shaped
    Reference --> Shaped
    Shaped --> GAE[GAE and fixed return targets]
    Critic --> GAE
    GAE --> Update[Minibatch actor and critic updates]
    Stored --> Update
    Update --> Rollout
```

Collect the rollout without gradients, compute and store fixed advantages and return targets, then recompute the current policy's log-probabilities and values for each minibatch update. Keep the old log-probabilities fixed across PPO epochs. Clear gradients before each update. Detach the reference log-probabilities, the advantages and the targets.

## 6. PyTorch loss utilities

These functions implement the numerical pieces, **not a complete trainer**. They assume finite tensors, no episode reset inside a row, and right-padded response masks with at least one valid token per sequence. `bootstrap` is zero at a true terminal and may be nonzero at a truncation. No values or logits may read future response tokens through the model's causal mask.

```python
import torch
import torch.nn.functional as F


def action_log_probs(logits, token_ids):
    # Full prompt+response: logits at position j predict token j+1.
    # Output: [batch, sequence_length - 1], before response masking.
    return F.log_softmax(logits[:, :-1].float(), dim=-1).gather(
        -1, token_ids[:, 1:].unsqueeze(-1)
    ).squeeze(-1)


@torch.no_grad()
def gae_returns(rewards, old_values, mask, bootstrap, gamma=1.0, lam=0.95):
    # rewards/old_values/mask: [B, T], response positions only.
    mask = mask.bool()
    if not mask.any(dim=1).all():
        raise ValueError("Each response must contain at least one valid token")
    if (mask[:, 1:] & ~mask[:, :-1]).any():
        raise ValueError("Expected right padding with no gaps")
    advantages = torch.zeros_like(rewards)
    running = torch.zeros_like(bootstrap)
    next_value = bootstrap.clone()
    for t in range(rewards.shape[1] - 1, -1, -1):
        valid = mask[:, t]
        delta = rewards[:, t] + gamma * next_value - old_values[:, t]
        candidate = delta + gamma * lam * running
        running = torch.where(valid, candidate, running)
        advantages[:, t] = torch.where(valid, running, 0.0)
        next_value = torch.where(valid, old_values[:, t], next_value)
    returns = torch.where(mask, advantages + old_values, 0.0)
    return advantages, returns


def ppo_loss(new_logps, old_logps, advantages, new_values, returns,
             mask, clip_eps=0.2, value_weight=0.5):
    # All inputs [B, T], aligned to sampled response actions.
    mask = mask.bool()
    if not mask.any():
        raise ValueError("No valid response tokens")
    # Select before exponentiation: padded logps do not enter the loss.
    ratio = (new_logps[mask] - old_logps.detach()[mask]).exp()
    adv = advantages.detach()[mask]
    actor = -torch.minimum(
        ratio * adv, ratio.clamp(1 - clip_eps, 1 + clip_eps) * adv
    ).mean()
    critic = (new_values[mask] - returns.detach()[mask]).square().mean()
    return actor + value_weight * critic, actor, critic
```

Align the response mask to the **shifted** next-token targets. `log_softmax` alone still has shape `[B,L,V]`; `gather` selects the sampled action and removes the vocabulary dimension. Keep EOS as a valid token when it belongs to the response. This example averages over valid tokens globally, so longer responses carry more weight; averaging per response is a different choice.

Checked with PyTorch 2.15.0 (CPU) on 2026-12-11 on a small right-padded batch: `gae_returns` matches GAE computed by hand, `action_log_probs` returns shape `[batch, sequence_length - 1]`, and `ppo_loss` runs on the aligned tensors.
