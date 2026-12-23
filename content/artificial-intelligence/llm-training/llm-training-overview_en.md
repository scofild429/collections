---
title: "I-B-01 LLM Training Overview"
permalink: ai/llm_training/llm_training_overview_en
---

[[llm-training-overview_zh|I-B-01 中文版]] · [[artificial-intelligence/llm-training/index|I-B LLM training]]

A **large language model** (LLM) writes text by guessing, again and again, what the next small piece of text (the next **token**) should be.

These notes explain how it turns text into that guess, how the huge amount of arithmetic is made fast, and how the model is improved afterwards using scores or human preferences. This page follows one token through the model, compares the methods used after the main training, and suggests an order to read the notes in. The background on learning from rewards (reinforcement learning) is in [[artificial-intelligence/reinforcement-learning/index|I-A Reinforcement Learning]].

## 1. The path from text to prediction

```mermaid
flowchart LR
    T["Text"] --> K["Tokenizer: IDs"]
    K --> E["Embedding table"]
    E --> B["Transformer blocks"]
    B --> O["Output projection: next-token logits"]
    B -.-> H["Extra heads: future tokens (MTP)"]
```

The model is a stack of identical layers called **Transformer blocks**. Inside each one, **attention** lets every position in the text look at the others and pick up what's relevant. Then a **feed-forward network**, or a mixture-of-experts layer, works on each position on its own. At the end, the model gives a score (a **logit**) to every possible next token.

| Step | What happens | Note |
|---|---|---|
| Tokenize and embed | Text becomes ID numbers, and each ID becomes a list of numbers (a vector) | [[llm-tokenizers-and-embeddings_en\|I-B-02 Tokenizers and Token Embeddings]] |
| Add position | The model marks where each token sits by rotating some of its numbers (RoPE). YaRN stretches this to handle longer texts | [[llm-position-encoding-rope-and-yarn_en\|I-B-03 Position Encoding: RoPE and YaRN]] |
| Attend | Attention is worked out in small tiles, without ever building the full table | [[llm-flashattention-and-online-softmax_en\|I-B-06 FlashAttention and Online Softmax]] |
| Feed forward | In MoE models, a router sends each token to a few specialist sub-networks (experts) | [[llm-mixture-of-experts_en\|I-B-04 Mixture of Experts]] |
| Predict | Scores for the next token, and optionally for a few tokens after it | [[llm-multi-token-prediction_en\|I-B-05 Multi-Token Prediction]] |
| Multiply matrices | Special GPU units (Tensor Cores) do the bulk arithmetic, mixing lower and higher precision | [[llm-tensor-cores-and-mixed-precision_en\|I-B-07 Tensor Cores and Mixed Precision]] |

## 2. Post-training methods compared

After the main training (pretraining), a model can be tuned further with scores (**rewards**) or with **preferences** (which of two answers is better). The methods differ in what they learn from and in which extra models they need while training. The **policy** is the model being trained; a **reference policy** is a frozen copy of it, used to stop it drifting too far.

| Method | Learns from | Extra models during training | Note |
|---|---|---|---|
| PPO | Scores for answers the model wrote (from a reward model, a checker or fixed rules) | A critic (a model that predicts scores), a reference policy, a source of scores | [[llm-rl-fine-tuning-with-ppo_en\|I-B-08 RL Fine-Tuning with PPO]] |
| GRPO | Scores for a group of answers to the same prompt | Reference policy and a source of scores; no critic | [[llm-grpo_en\|I-B-09 GRPO]] |
| DPO | A ready-made collection of answer pairs, one preferred and one rejected | Reference policy; no separate reward model | [[llm-dpo_en\|I-B-10 DPO]] |
| On-policy distillation | A stronger "teacher" model's outputs, on text the "student" model started | Teacher | Section 2.1 |

### 2.1 On-policy distillation (open topic)

This is a topic I still want to study. The idea: let the student model start some answers, then train it to match what a teacher model would write next, or the teacher's probabilities for each token, at those points. That way the teacher gives advice in exactly the situations the student really gets itself into.

A complete method has to pin down several choices:

- how the student's text is sampled;
- which way round the difference between the two models is measured;
- how tokens or whole answers are weighted;
- what access there is to the teacher;
- whether the effect of the sampling on training is estimated or ignored.

This section doesn't describe a particular published method or a tested training recipe.

## 3. Reading order

The table in section 1 follows the path of a token through the model. To read the notes, follow their codes instead. [[llm-tokenizers-and-embeddings_en|I-B-02 Tokenizers and Token Embeddings]] to [[llm-multi-token-prediction_en|I-B-05 Multi-Token Prediction]] explain how the model is built. [[llm-flashattention-and-online-softmax_en|I-B-06 FlashAttention]] and [[llm-tensor-cores-and-mixed-precision_en|I-B-07 Tensor Cores]] explain how a GPU runs it fast, and you can read these two at any point.

For the tuning methods, start with [[rl-policy-gradient-and-actor-critic_en|I-A-04 Policy Gradient and Actor-Critic]], then PPO, then GRPO (a variation on PPO), and finally DPO, which swaps the whole reward-learning loop for a simpler preference score.
