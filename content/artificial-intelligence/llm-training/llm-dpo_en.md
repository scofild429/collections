---
title: "I-B-10 DPO"
permalink: ai/llm_training/llm_dpo_en
---

[[llm-dpo_zh|I-B-10 中文版]] · [[artificial-intelligence/llm-training/index|I-B LLM training]] · [[llm-training-overview_en|I-B-01 LLM Training Overview]]

**DPO** (Direct Preference Optimization) teaches a language model from a ready-made collection of answer pairs. In each pair, people preferred one answer and rejected the other. Unlike PPO, DPO doesn't need a separate model trained to give scores (a reward model). This page shows step by step where the DPO training formula comes from, then lists the assumptions behind it and the details that matter in practice. Fine-tuning with reinforcement learning is covered in [[llm-rl-fine-tuning-with-ppo_en|I-B-08 RL Fine-Tuning of LLMs with PPO]].

## 1. The KL-regularized reward objective

The starting point is the usual goal for tuning with rewards: get high scores, but don't drift too far from the original model. **KL divergence** measures how different two probability distributions are, and $\beta$ sets how hard drifting is punished. Fix a prompt $x$, let $\beta>0$, call the original (reference) model $\pi_{ref}$, and assume the normalizing sum $Z(x)$ below is finite. Only answers the reference model could give at all are considered. The goal is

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

**Step 1: rewrite the goal.** Put $\pi^*$ into the goal and combine the logarithm terms. This gives

$$
J_x(\pi)=\beta\log Z(x)-\beta D_{KL}(\pi(\cdot|x)\|\pi^*(\cdot|x)).
$$

**Step 2: read off the best policy.** For a fixed reward, $Z(x)$ doesn't depend on the model being trained. So getting the highest score is the same as making this KL divergence as small as possible, which happens when $\pi=\pi^*$. That's true if any distribution at all is allowed. A real model with limited parameters, trained in a limited way, may not get there.

## 3. The reward expressed through the policy

**Step 3: turn it around.** Solve the formula for $\pi^*$ for the reward instead:

$$
r(x,y)=\beta\log\frac{\pi^*(y|x)}{\pi_{ref}(y|x)}+\beta\log Z(x).
$$

DPO uses the model being trained, $\pi_\theta$, in place of $\pi^*$ in this formula, which gives a reward that's defined by the model itself (an implicit reward). This is just a different way to write the reward. It doesn't prove that whatever model you have now is already the best one for the original reward.

## 4. The Bradley–Terry model and the DPO loss

**Step 4: model the preferences.** The **Bradley–Terry model** is an *assumption* about how people choose between two answers: the higher the score difference, the more likely the better-scored answer wins. With $\sigma$, the S-shaped sigmoid function that turns any number into a probability, the chance that the winner $y_w$ is preferred over the loser $y_l$ is

$$
P(y_w\succ y_l|x)=\sigma(r(x,y_w)-r(x,y_l)).
$$

**Step 5: put it together.** Substitute the reward from step 3. Both answers belong to the same prompt, so the $\beta\log Z(x)$ terms cancel in the subtraction. That's the key point: the hard-to-compute $Z(x)$ disappears. Training then makes the observed preferences as likely as possible, which gives the DPO loss

$$
\mathcal L_{DPO}=-\mathbb E_{(x,y_w,y_l)}\log\sigma\left(
\beta\left[\log\frac{\pi_\theta(y_w|x)}{\pi_{ref}(y_w|x)}
-\log\frac{\pi_\theta(y_l|x)}{\pi_{ref}(y_l|x)}\right]\right).
$$

## 5. Practical details and limits

The log-probability of an answer is the sum of the log-probabilities of its tokens, each given the tokens before it. The original form adds them up; it doesn't average over the answer's length. In training, count only the answer's tokens, not the prompt or the padding, and use `logsigmoid`, which avoids rounding trouble.

[DPO](https://arxiv.org/html/2305.18290v3) can learn straight from a ready-made set of preference pairs, without training a separate reward model. But real preference data doesn't automatically follow the Bradley–Terry assumption, and with limited data and training you won't get a "perfect" match to human preferences.
