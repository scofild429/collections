---
title: "I.E.00 Post-training"
cssclasses: [reading-index]
---

Choose a training objective by the feedback available. PPO and GRPO use rewards for generated responses. DPO starts with pairs of preferred and rejected responses.

- **[[llm-rl-fine-tuning-with-ppo_en|I.E.01 RL Fine-Tuning of LLMs with PPO]]** — Treat tokens as actions, estimate advantages with GAE and follow VPG through TRPO to PPO. Check the loss functions in PyTorch. For the role of the critic, review [[rl-policy-gradient-and-actor-critic_en|I.B.02 policy gradients and actor-critic]].
- **[[llm-grpo_en|I.E.02 GRPO]]** — Estimate each response’s advantage relative to its group without training a critic.
- **[[llm-dpo_en|I.E.03 DPO]]** — Derive the preference loss from the KL-regularized reward objective. The training overview also records an open question about [[llm-training-overview_en#2.1 On-policy distillation (open topic)|I.C.01 on-policy distillation]].
