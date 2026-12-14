---
title: "LLM Training"
---

# LLM Training

How large language models are built and trained: the tokenizer and embeddings, position encoding, attention kernels and mixture-of-experts layers, then post-training with PPO, GRPO and DPO. Start with [[LLM_Training_Overview_EN|LLM Training Overview]], which follows one token through the model and compares the post-training methods. Every note below links to its Chinese version at the top.

中文：从 [[LLM_Training_Overview_ZH|LLM 训练总览]] 开始；每篇笔记顶部都有中文版链接。

## Model architecture

What happens to a token inside the model.

1. [[LLM_Tokenizers_and_Embeddings_EN|LLM Tokenizers and Token Embeddings]]: BPE training, vocabulary size, tensor shapes, trainable embeddings and embedding width.
2. [[LLM_Position_Encoding_RoPE_and_YaRN_EN|Position Encoding: RoPE and YaRN]]: why position is needed, the common methods, RoPE with code, and YaRN context extension.
3. [[LLM_Mixture_of_Experts_EN|Mixture of Experts]]: routing, shared experts, and two ways to balance the load.
4. [[LLM_Multi_Token_Prediction_EN|Multi-Token Prediction]]: MTP versus speculative decoding, and an unvalidated proposal that combines MTP with a value head.

## Efficient computation

How attention and matrix products run fast on GPUs.

1. [[LLM_FlashAttention_and_Online_Softmax_EN|FlashAttention and Online Softmax]]: block-wise softmax summaries and exact attention computed in tiles.
2. [[LLM_Tensor_Cores_and_Mixed_Precision_EN|Tensor Cores and Mixed Precision]]: what a Tensor Core instruction computes and what FP32 accumulation fixes.

## Post-training

Tuning a pretrained model with rewards or preferences.

1. [[LLM_RL_Fine_Tuning_with_PPO_EN|RL Fine-Tuning of LLMs with PPO]]: tokens as actions, GAE, from VPG through TRPO to PPO, and PyTorch loss functions.
2. [[LLM_GRPO_EN|GRPO]]: group-relative advantages without a critic.
3. [[LLM_DPO_EN|DPO]]: the preference loss derived from the KL-regularized reward objective.
