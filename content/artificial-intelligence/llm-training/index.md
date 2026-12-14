---
title: "I-B LLM training"
permalink: ai/llm_training/index
cssclasses: [reading-index]
---

Trace a token from the tokenizer to the output layer, see how attention and matrix products run on the GPU, then compare the ways to tune a model with rewards or preferences.

- **[[llm-training-overview_en|I-B-01 LLM Training Overview]]** — Trace one token through the model and compare the objectives used in post-training.
- **[[llm-tokenizers-and-embeddings_en|I-B-02 Tokens and Embeddings]]** — Train a BPE tokenizer and follow token IDs into trainable embeddings. Relate vocabulary size and embedding width to tensor shapes.
- **[[llm-position-encoding-rope-and-yarn_en|I-B-03 Position Encoding]]** — Compare ways to represent position, implement RoPE and see how YaRN extends the context.
- **[[llm-mixture-of-experts_en|I-B-04 Mixture of Experts]]** — Trace how a router selects experts, where shared experts fit and how two balancing methods distribute the load.
- **[[llm-multi-token-prediction_en|I-B-05 Multitoken Prediction]]** — Compare MTP with speculative decoding. The proposal to combine MTP with a value head remains unvalidated. Continue with [[llm-flashattention-and-online-softmax_en|I-B-06 GPU acceleration]] to see how attention and matrix products run on the hardware.
- **[[llm-flashattention-and-online-softmax_en|I-B-06 FlashAttention]]** — Combine block-wise softmax summaries to compute exact attention one tile at a time.
- **[[llm-tensor-cores-and-mixed-precision_en|I-B-07 Tensor Cores]]** — Work through a Tensor Core instruction and see which precision problems FP32 accumulation addresses. Use [[hpc-peak-flops-and-roofline_en|II-A-03 the roofline model]] to relate throughput to memory bandwidth.
- **[[llm-rl-fine-tuning-with-ppo_en|I-B-08 PPO Fine-Tuning]]** — Treat tokens as actions, estimate advantages with GAE and follow VPG through TRPO to PPO. Check the loss functions in PyTorch. For the role of the critic, review [[rl-policy-gradient-and-actor-critic_en|I-A-04 policy gradients and actor-critic]].
- **[[llm-grpo_en|I-B-09 GRPO]]** — Estimate each response’s advantage relative to its group without training a critic.
- **[[llm-dpo_en|I-B-10 DPO]]** — Derive the preference loss from the KL-regularized reward objective. The training overview also records an open question about [[llm-training-overview_en#2.1 On-policy distillation (open topic)|I-B-01 on-policy distillation]].
