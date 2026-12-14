---
title: "LLM Training Overview"
---

# LLM Training Overview

中文版：[[LLM_Training_Overview_ZH]] · Index: [[AI/LLM_Training/index|LLM Training]]

How a large language model turns text into a prediction of the next token, how that computation is made fast, and how the model is tuned afterwards with rewards or preferences. This overview follows one token through the model, compares the post-training methods, and suggests a reading order. The reinforcement-learning background is in [[AI/Reinforcement_Learning/index|Reinforcement Learning]].

## 1. The path from text to prediction

```mermaid
flowchart LR
    T["Text"] --> K["Tokenizer: IDs"]
    K --> E["Embedding table"]
    E --> B["Transformer blocks"]
    B --> O["Output projection: next-token logits"]
    B -.-> H["Extra heads: future tokens (MTP)"]
```

Inside each Transformer block, attention mixes information between positions, and a feed-forward network, or a mixture-of-experts layer, transforms each position.

| Step | What happens | Note |
|---|---|---|
| Tokenize and embed | Text becomes IDs, and IDs become vectors | [[LLM_Tokenizers_and_Embeddings_EN\|Tokenizers and Token Embeddings]] |
| Add position | Queries and keys are rotated by position (RoPE); YaRN stretches the context | [[LLM_Position_Encoding_RoPE_and_YaRN_EN\|Position Encoding: RoPE and YaRN]] |
| Attend | Softmax attention, computed in tiles without the full matrix | [[LLM_FlashAttention_and_Online_Softmax_EN\|FlashAttention and Online Softmax]] |
| Feed forward | In MoE models, a router sends each token to a few experts | [[LLM_Mixture_of_Experts_EN\|Mixture of Experts]] |
| Predict | Next-token logits, optionally several future tokens | [[LLM_Multi_Token_Prediction_EN\|Multi-Token Prediction]] |
| Multiply matrices | Tensor Core multiply-accumulate in mixed precision | [[LLM_Tensor_Cores_and_Mixed_Precision_EN\|Tensor Cores and Mixed Precision]] |

## 2. Post-training methods compared

After pretraining, a model can be tuned with rewards or preferences. The methods differ in what they learn from and in which extra models they need during training:

| Method | Learns from | Extra models during training | Note |
|---|---|---|---|
| PPO | Rewards for sampled responses (reward model, verifier or rules) | Critic, reference policy, reward source | [[LLM_RL_Fine_Tuning_with_PPO_EN\|RL Fine-Tuning with PPO]] |
| GRPO | Rewards for a group of responses to the same prompt | Reference policy and reward source; no critic | [[LLM_GRPO_EN\|GRPO]] |
| DPO | Offline pairs of preferred and rejected responses | Reference policy; no explicit reward model | [[LLM_DPO_EN\|DPO]] |
| On-policy distillation | A teacher's outputs on prefixes that the student generated | Teacher | Section 2.1 |

### 2.1 On-policy distillation (open topic)

A topic for further study: generate prefixes with the student, then train the student on a teacher's outputs or token distributions for those prefixes. This exposes the teacher to the contexts the student actually visits. A complete algorithm must specify the sampling policy, the direction of the divergence, the token or sequence weighting, the access to the teacher, and whether gradients through the sampling are estimated or ignored. This section does not describe a particular published method or a validated training recipe.

## 3. Reading order

Read the architecture notes in the order of the table in section 1; the Tensor Core note can be read at any point. For post-training, start with [[RL_Policy_Gradient_and_Actor_Critic_EN|Policy Gradient and Actor-Critic]], then read PPO, then GRPO, which modifies PPO, and finally DPO, which replaces the RL loop with a preference loss.
