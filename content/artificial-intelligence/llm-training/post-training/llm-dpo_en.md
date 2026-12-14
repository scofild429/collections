---
title: "I.E.03 DPO: Direct Preference Optimization"
permalink: ai/llm_training/llm_dpo_en
---

[[llm-dpo_zh|I.E.03 中文版]] · [[artificial-intelligence/llm-training/post-training/index|I.E.00 Post-training]] · [[llm-training-overview_en|I.C.01 LLM Training Overview]]

DPO trains a language model directly on offline pairs of a preferred and a rejected response, without training a separate, explicit reward model. This note derives the DPO loss from the KL-regularized reward objective, then lists the assumptions behind it and the details that matter in practice. RL-based fine-tuning is covered in [[llm-rl-fine-tuning-with-ppo_en|I.E.01 RL Fine-Tuning of LLMs with PPO]].

## 1. The KL-regularized reward objective

Fix a prompt $x$, let $\beta>0$, let the reference policy be $\pi_{ref}$, and assume the partition function is finite. Within the support of the reference policy, consider

$$
J_x(\pi)=\mathbb E_{y\sim\pi(\cdot|x)}[r(x,y)]
-\beta D_{KL}(\pi(\cdot|x)\|\pi_{ref}(\cdot|x)).
$$

## 2. The optimal policy

Define

$$
Z(x)=\sum_y\pi_{ref}(y|x)e^{r(x,y)/\beta},\qquad
\pi^*(y|x)=\frac{\pi_{ref}(y|x)e^{r(x,y)/\beta}}{Z(x)}.
$$

Substituting and combining the logarithm terms gives

$$
J_x(\pi)=\beta\log Z(x)-\beta D_{KL}(\pi(\cdot|x)\|\pi^*(\cdot|x)).
$$

For a fixed reward, $Z(x)$ does not depend on the policy being optimized, so maximizing the original objective is equivalent to minimizing this KL divergence. If the optimization ranges over the full space of distributions, the optimum is $\pi^*$; a parameterized model and its training process may not reach it in practice.

## 3. The reward expressed through the policy

Solving for the reward:

$$
r(x,y)=\beta\log\frac{\pi^*(y|x)}{\pi_{ref}(y|x)}+\beta\log Z(x).
$$

DPO uses the policy $\pi_\theta$ to parameterize an implicit reward. This is a reparameterization of the reward; it does not prove that an arbitrary current policy already equals the optimal policy for the original reward.

## 4. The Bradley–Terry model and the DPO loss

Under the Bradley–Terry **modeling assumption**, the preference probability is

$$
P(y_w\succ y_l|x)=\sigma(r(x,y_w)-r(x,y_l)).
$$

For two responses to the same prompt, the subtraction cancels the terms that depend only on $x$, which gives

$$
\mathcal L_{DPO}=-\mathbb E_{(x,y_w,y_l)}\log\sigma\left(
\beta\left[\log\frac{\pi_\theta(y_w|x)}{\pi_{ref}(y_w|x)}
-\log\frac{\pi_\theta(y_l|x)}{\pi_{ref}(y_l|x)}\right]\right).
$$

## 5. Practical details and limits

The log-probability of a response is the sum of the conditional log-probabilities of its tokens; the original form does not average over the response length. In training, mask the prompt and the padding correctly, and use the numerically stable `logsigmoid`.

[DPO](https://arxiv.org/html/2305.18290v3) can use offline preference pairs directly, without training a separate, explicit reward model. But preference data does not automatically satisfy the Bradley–Terry assumption, and finite data and optimization do not guarantee a "perfect human-preference distribution".
