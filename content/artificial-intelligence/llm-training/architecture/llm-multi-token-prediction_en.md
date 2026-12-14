---
title: "I.C.05 Multi-Token Prediction"
permalink: ai/llm_training/llm_multi_token_prediction_en
---

[[llm-multi-token-prediction_zh|I.C.05 中文版]] · [[artificial-intelligence/llm-training/architecture/index|I.C.00 Model architecture]] · [[llm-training-overview_en|I.C.01 LLM Training Overview]]

Multi-token prediction (MTP) trains a model to predict several future tokens, not only the next one. This note separates MTP from speculative decoding, then describes an unvalidated research proposal that combines MTP heads with a value head on a shared backbone, and how such a proposal would have to be evaluated. Shared actor-critic backbones in general are covered in [[rl-policy-gradient-and-actor-critic_en#6. Shared or separate networks|I.B.02 Policy Gradient and Actor-Critic]].

## 1. MTP versus speculative decoding

**Multi-token prediction (MTP)** trains extra predictions of future tokens. **Speculative decoding** proposes tokens and verifies them with a target model; a smaller draft model is one way to produce the proposals. These are distinct ideas, although MTP heads can support speculative decoding. Preserving the target model's sampling distribution needs correct rejection and correction sampling, not simply "accept if plausible". Sources: [MTP](https://arxiv.org/abs/2404.19737), [speculative decoding](https://arxiv.org/abs/2211.17192).

## 2. A research proposal: shared backbone, value head and MTP loss

The idea of "MTP as an implicit critic" is an **unvalidated design proposal**, not a published algorithm established by these notes. Adding a scalar value head still introduces a critic, even without a separate critic backbone. MTP token prediction alone is not value learning.

A coherent baseline design defines $V_\psi(s_t)$ as the value of the **current** prefix. With a target estimate $V_{\bar\psi}$:

$$
y_t=r_{t+1}+\gamma(1-d_t)V_{\bar\psi}(s_{t+1}),\qquad
\hat A_t=\operatorname{stopgrad}(y_t-V_\psi(s_t)),
$$

$$
L_{\rm actor}=-\hat A_t\log\pi_\theta(a_t\mid s_t),\qquad
L_V=(V_\psi(s_t)-\operatorname{stopgrad}(y_t))^2,
$$

$$
L=L_{\rm actor}+c_VL_V+c_{\rm MTP}L_{\rm MTP}+c_{\rm LM}L_{\rm LM}.
$$

The direct actor expression assumes appropriately sampled fresh data; repeated updates need a justified off-policy or PPO-style treatment. The token losses require explicit supervised targets. Omitting the actor term does not, by itself, implement policy-gradient reward optimization.

```text
prefix s_t -> shared backbone -> policy head -> action a_t
                            -> value head  -> V(s_t)
                            -> MTP heads   -> future-token predictions
next prefix s_(t+1) -> value estimate -> detached TD target for V(s_t)
```

If a lookahead head instead claims to predict $V(s_{t+k})$, specify whether it conditions on sampled future tokens or marginalizes over them. It cannot know a realized future prefix before those actions occur.

## 3. Stability and evaluation

An exponential moving average, $\bar\psi\leftarrow\tau\psi+(1-\tau)\bar\psi$, differs from periodic hard copying. Copying only the value or MTP head does not freeze its target function if the shared backbone keeps changing. A small output layer is cheap, but a complete MTP module may contain substantial transformer computation; its size depends on the architecture.

The proposal may save memory compared with two full backbones, but the savings and the learning quality have to be measured. Bootstrapping does not reveal exactly which token caused a reward, and MTP does not guarantee better planning or lower variance. There is no established "golden" loss ratio, and no general justification for fixing the value coefficient to `0.1`.

Compare against a standard shared-backbone actor-critic and suitable PPO or GRPO baselines ([[llm-rl-fine-tuning-with-ppo_en|I.E.01 PPO]], [[llm-grpo_en|I.E.02 GRPO]]). Measure reward, held-out language quality, value calibration, memory and throughput. Ablate the MTP loss, the target-update strategy and the loss weights before claiming a benefit.
