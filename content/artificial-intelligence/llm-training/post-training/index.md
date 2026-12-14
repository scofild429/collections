---
title: "Post-training"
---

Choose a training objective by the feedback available. PPO and GRPO use rewards for generated responses. DPO starts with pairs of preferred and rejected responses.

1. [[llm-rl-fine-tuning-with-ppo_en|RL Fine-Tuning of LLMs with PPO]] — tokens as actions, GAE, from VPG through TRPO to PPO, and PyTorch loss functions.
2. [[llm-grpo_en|GRPO]] — group-relative advantages without a critic.
3. [[llm-dpo_en|DPO]] — the preference loss derived from the KL-regularized reward objective.

## Related

For the role of a critic, start with [[rl-policy-gradient-and-actor-critic_en|policy gradients and actor-critic]]. The training overview also records an open question about [[llm-training-overview_en#2.1 On-policy distillation (open topic)|on-policy distillation]].
