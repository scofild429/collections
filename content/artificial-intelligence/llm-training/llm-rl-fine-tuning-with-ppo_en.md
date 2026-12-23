---
title: "I-B-08 PPO Fine-Tuning"
permalink: ai/llm_training/llm_rl_fine_tuning_with_ppo_en
---

[[llm-rl-fine-tuning-with-ppo_zh|I-B-08 中文版]] · [[artificial-intelligence/llm-training/index|I-B LLM training]] · [[llm-training-overview_en|I-B-01 LLM Training Overview]]

**Reinforcement learning** (RL) teaches by trial and reward: try something, get a score, do more of what scored well. It can be used to improve a language model. Each token the model writes counts as one **action**, and the finished answer gets a score (a **reward**).

This page sets up that way of looking at it. Then it covers how to estimate which tokens helped (advantages and GAE) and what the score-predicting critic learns from. It follows the methods from the basic policy gradient through TRPO to **PPO** (Proximal Policy Optimization), and ends with one full round of PPO and PyTorch code for its loss. General RL background is in [[rl-policy-gradient-and-actor-critic_en|I-A-04 Policy Gradient and Actor-Critic]]. [[llm-grpo_en|I-B-09 GRPO]] drops the critic, and [[llm-dpo_en|I-B-10 DPO]] learns from preference pairs without RL.

## 1. Tokens as actions

For a prompt $x$ and answer tokens $y_0,\ldots,y_{T-1}$, the **state** $s_t=(x,y_{<t})$ is the prompt plus the answer so far, the **action** $a_t=y_t$ is the next token, and the next state simply adds that token on. The answer may end with a special end token (EOS). If you cut answers off at a length limit, you have to decide explicitly whether that counts as a real ending or a cut (truncation).

The model, or **policy**, is $\pi_\theta$, and $\theta$ stands for its weights. Assume the starting prompts and the way states follow from actions don't depend on $\theta$. Then one full run (a **trajectory**) $\tau=(s_0,a_0,\ldots,s_{T-1},a_{T-1},s_T)$ has the probability

$$
P_\theta(\tau)=\rho_0(s_0)\prod_{t=0}^{T-1}\pi_\theta(a_t\mid s_t)p(s_{t+1}\mid s_t,a_t),
$$

and

$$
J(\theta)=\mathbb E_{\tau\sim\pi_\theta}[R(\tau)],\qquad
\nabla_\theta\log P_\theta(\tau)=\sum_{t=0}^{T-1}\nabla_\theta\log\pi_\theta(a_t\mid s_t).
$$

$J(\theta)$ is the average reward, the thing to make as large as possible. Here $T$ is the number of actions in this trajectory, not the number of possible actions.

The terms that don't depend on $\theta$ drop out when you take the log and the gradient, which is why only the policy's own probabilities remain. So $\nabla_\theta\mathbb E[R(\tau)]=\mathbb E[R(\tau)\nabla_\theta\log P_\theta(\tau)]$, as long as the reward itself doesn't depend on $\theta$; [[rl-policy-gradient-and-actor-critic_en#3.1 From the objective to the estimator|I-A-04 the derivation]] shows each step.

If part of the reward does depend directly on $\theta$, its derivative has to be handled separately. For language model answers, which always end, the discount $\gamma=1$ (no discounting) is common, but not a rule.

## 2. Advantage estimates and GAE

The **advantage** answers "was this token better or worse than usual from here?". The value $V$, the action value $Q$ and the advantage $A=Q-V$ are defined in [[rl-mdp-and-bellman-equations_en#3. Value functions and advantage|I-A-01 value functions and advantage]]. Below, $r_{t+1}$ is the reward that comes after action $a_t$; some books write the same reward as $r_t$.

One way to estimate it: add up the actual rewards for $n$ steps, then use the critic's estimate $V$ for everything after that. With $V=0$ once the answer has ended, the $n$-step estimate is

$$
\hat A_t^{(n)}=\sum_{k=0}^{n-1}\gamma^k r_{t+k+1}+\gamma^nV_{\rm old}(s_{t+n})-V_{\rm old}(s_t)
=\sum_{k=0}^{n-1}\gamma^k\delta_{t+k},
$$

where $\delta_t=r_{t+1}+\gamma V_{\rm old}(s_{t+1})-V_{\rm old}(s_t)$ is the one-step surprise: what actually happened minus what was expected. The estimate adds up real **rewards** along the way and uses an estimate only once, at the end (**bootstrapping**). The steps in between aren't a sum of value estimates. Short $n$ gives steady but possibly biased estimates; long $n$ gives unbiased but noisy ones. **Generalized advantage estimation** (GAE) blends all $n$ with weights that shrink by $\lambda$ at each step. For a run (rollout) of length $T$:

$$
\hat A_t^{\rm GAE}=\sum_{l=0}^{T-t-1}(\gamma\lambda)^l\delta_{t+l},
\qquad \hat G_t=\hat A_t^{\rm GAE}+V_{\rm old}(s_t).
$$

Use zero as the final value when the answer really ended, and the critic's estimate when it was only cut off. The weights for the endless mix of $n$-step estimates are $(1-\lambda)\lambda^{n-1}$. For a run that ends, the leftover weight has to go to the last estimate; you can't just stop the series. GAE doesn't need a trained reward model: the rewards can also come from fixed rules or automatic checkers. See [GAE](https://arxiv.org/html/1506.02438v6).

## 3. Critic targets

The **critic** predicts the **return**, the total reward still to come. It learns by making its predictions closer to the target $\hat G_t$ from section 2, which is held fixed:

$$
L_V(\psi)=\mathbb E_t[(V_\psi(s_t)-\operatorname{stopgrad}(\hat G_t))^2].
$$

The target must stay fixed during this update ("stopgrad" means training doesn't change it). If you write $(V_\psi-(\hat A+V_\psi))^2$ without fixing it, the same trainable $V_\psi$ appears on both sides, the prediction cancels out, and the gradient is wrong.

## 4. From VPG to TRPO to PPO

### 4.1 Vanilla policy gradient (VPG)

The basic method pushes up the probability of each token in proportion to its advantage. For an episode that ends and has no discounting, the estimate of the gradient is

$$
\hat g=\sum_{t=0}^{T-1}\nabla_\theta\log\pi_\theta(a_t\mid s_t)\hat A_t.
$$

VPG makes this sum of log-probabilities, weighted by fixed advantages, as large as possible. With discounting, the formula gets an extra $\gamma^t$ factor in front ([[rl-policy-gradient-and-actor-critic_en#3. REINFORCE and the log-derivative trick|I-A-04 REINFORCE]]). Subtracting a **baseline** that depends only on the state makes the estimate less noisy without making it wrong on average. Advantages that are themselves estimates can make it slightly wrong (biased). While the policy (the **actor**) is updated, the advantages are held fixed. How big each step is, and how noisy the estimates are, decide whether training stays stable.

### 4.2 TRPO

VPG's problem is that one big step can wreck the policy. **TRPO** limits how far each update may move. The data was produced by the old policy $\pi_{\rm old}$. The **ratio** $\rho_t(\theta)=\pi_\theta(a_t\mid s_t)/\pi_{\rm old}(a_t\mid s_t)$ says how much more or less likely the new policy makes each token. TRPO maximizes a stand-in goal (a **surrogate**) built from these ratios, while keeping the average KL divergence, a measure of how different the two policies are, below a limit $\delta$:

$$
\max_\theta\;\mathbb E_{t\sim\pi_{\rm old}}[\rho_t(\theta)\hat A_t],
\qquad\text{subject to }\mathbb E_t[D_{KL}(\pi_{\rm old}(\cdot\mid s_t)\|\pi_\theta(\cdot\mid s_t))]\le\delta.
$$

It uses states the old policy visited, and the optimization is only approximate. The ratio corrects for which tokens are chosen, but not exactly for which states you end up in. So the average-KL limit doesn't guarantee that every update makes things better. Real TRPO only approximates its theory, and the ratio alone doesn't make it safe to reuse old data as often as you like. See [TRPO](https://arxiv.org/abs/1502.05477).

### 4.3 PPO

PPO gets a similar effect more simply. Instead of a hard limit, it **clips** the ratio, so there's no reward for pushing it beyond $1\pm\epsilon$:

$$
L^{\rm CLIP}=\mathbb E_t[\min(\rho_t\hat A_t,\operatorname{clip}(\rho_t,1-\epsilon,1+\epsilon)\hat A_t)].
$$

The **actor** minimizes $\mathcal L_{actor}=-L^{\rm CLIP}$. The full loss adds the critic loss from section 3, with a weight, and optionally a bonus for keeping some randomness (an **entropy** bonus, subtracted from the loss). Clipping only removes the *incentive* to move further. It is **not** a hard limit on every ratio or on the KL divergence, and it doesn't guarantee steady improvement. $\epsilon$ is a setting you tune (a **hyperparameter**). PPO is widely used, but it isn't the only standard way to align language models. See [PPO](https://arxiv.org/abs/1707.06347).

## 5. One PPO rollout and update

One round has several models and ideas that are easy to mix up. Keep them apart:

| Component | Role |
|---|---|
| Current actor | The policy being trained |
| Old policy | The policy that wrote this batch of answers (the **rollout**). Store its log-probability for each token |
| Reference policy | Usually a frozen anchor that the model is kept close to. Not the same as the old policy |
| Reward source | A trained reward model, an automatic checker or a rule-based score |
| Critic | Predicts the total (shaped) reward still to come from each prefix, not just the next token's reward |

The reward is usually reshaped with a penalty for drifting from the reference. With $\ell_t^{\rm old}$ and $\ell_t^{\rm ref}$, the log-probabilities of the chosen token under the old and the reference policy, one common way to do it during the rollout is

$$
\tilde r_{t+1}=r_{t+1}-\beta(\ell_t^{\rm old}-\ell_t^{\rm ref}).
$$

For a single token, this log-ratio can be negative. Averaged over the old policy's choices, it equals the KL divergence $D_{KL}(\pi_{\rm old}\|\pi_{\rm ref})$ at that state. A single score for the whole answer is added at the last real token of the answer, not at every token.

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

The order of work: write the answers without tracking gradients. Compute the advantages and return targets once and store them. Then, for each small batch (**minibatch**) of updates, recompute the current policy's log-probabilities and values. Keep the old log-probabilities the same over all PPO passes (**epochs**) through the data. Clear the gradients before each update. Make sure the reference log-probabilities, the advantages and the targets are held fixed (detached).

## 6. PyTorch loss utilities

These functions do the number-crunching parts, **not a complete training program**. They assume: no infinite or missing numbers, one answer per row, answers padded at the right end, and at least one real token in every answer (marked in a **mask**). `bootstrap` is zero where an answer really ended and may be non-zero where it was cut off. The model's causal mask must make sure no value or score can peek at later tokens of the answer.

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

Line the answer mask up with the targets **shifted by one**, because the scores at position $j$ predict token $j+1$. `log_softmax` on its own still has the shape `[B,L,V]`, with a probability for every word in the vocabulary. `gather` picks out the token that was actually chosen and drops the vocabulary dimension. Count EOS as a real token when it's part of the answer. This example averages over all real tokens in the batch together, so longer answers count for more. Averaging each answer first is a different, equally possible choice.

Checked with PyTorch 2.15.0 (CPU) on 2026-12-11 on a small batch padded at the right: `gae_returns` matches GAE worked out by hand, `action_log_probs` returns the shape `[batch, sequence_length - 1]`, and `ppo_loss` runs on the lined-up tensors.
