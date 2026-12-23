---
title: "I-B-05 Multitoken Prediction"
permalink: ai/llm_training/llm_multi_token_prediction_en
---

[[llm-multi-token-prediction_zh|I-B-05 中文版]] · [[artificial-intelligence/llm-training/index|I-B LLM training]] · [[llm-training-overview_en|I-B-01 LLM Training Overview]]

A language model is normally trained to guess only the next token. **Multi-token prediction** (MTP) trains it to guess the next few tokens as well.

This page first separates MTP from a similar-sounding speed trick, speculative decoding. It then describes an untested research idea: putting MTP and a "how good is this situation" estimate (a value head) on top of one shared model, and how that idea would have to be tested. Sharing one model between a policy and a critic in general is covered in [[rl-policy-gradient-and-actor-critic_en#6. Shared or separate networks|I-A-04 Policy Gradient and Actor-Critic]].

## 1. MTP versus speculative decoding

**Multi-token prediction (MTP)** adds extra outputs (**heads**) during training that guess tokens further ahead. **Speculative decoding** is a way to write text faster: something cheap suggests several tokens, and the main (target) model checks them all in one go. A smaller "draft" model is one way to make the suggestions. These are different ideas, although MTP heads can be used to make the suggestions. To make sure the output is just as random, in the same way, as if the target model had written it alone, the check needs a careful accept-or-correct rule, not simply "accept if it looks plausible". Sources: [MTP](https://arxiv.org/abs/2404.19737), [speculative decoding](https://arxiv.org/abs/2211.17192).

## 2. A research proposal: shared backbone, value head and MTP loss

The idea of "MTP as a hidden critic" is an **untested design idea**, not a published method that these notes prove. Adding a head that outputs one number for the value is still adding a critic, even if it shares the main model instead of having its own. Guessing future tokens on its own isn't the same as learning values.

Some terms: the **prefix** $s_t$ is the text so far, the **action** $a_t$ is the next token, the **reward** $r$ is a score, and the **value** $V(s_t)$ estimates how much reward to expect from here on. A sensible starting design defines $V_\psi(s_t)$ as the value of the **current** prefix. With a slowly updated copy $V_{\bar\psi}$ used as the target:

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

The actor term as written assumes freshly sampled data from the current model. Updating several times on the same data needs a proper correction, such as the one PPO uses. The token losses need real target tokens to compare with. And if you leave out the actor term, nothing is left that actually pushes the model towards higher rewards.

```text
prefix s_t -> shared backbone -> policy head -> action a_t
                            -> value head  -> V(s_t)
                            -> MTP heads   -> future-token predictions
next prefix s_(t+1) -> value estimate -> detached TD target for V(s_t)
```

If a look-ahead head claims to predict $V(s_{t+k})$ instead, you have to say whether it's given particular future tokens or averages over all the possible ones. It can't know which future text will actually happen before those tokens are chosen.

## 3. Stability and evaluation

There are two ways to keep the target copy up to date. A moving average, $\bar\psi\leftarrow\tau\psi+(1-\tau)\bar\psi$, blends in a little of the new weights at each step. That's different from copying all the weights every so often. Copying only the value head or the MTP head doesn't hold the target still if the shared model underneath keeps changing. A small output layer is cheap, but a full MTP module can contain a lot of Transformer computation; how much depends on the design.

The idea might save memory compared with two full models, but both the savings and how well it learns have to be measured. Estimating values from other estimates (**bootstrapping**) doesn't tell you exactly which token earned a reward, and MTP doesn't guarantee better planning or less noisy training. There's no proven "golden" mix of the losses, and no general reason to fix the value weight at `0.1`.

Compare it with a standard actor-critic on a shared model and with suitable PPO or GRPO setups ([[llm-rl-fine-tuning-with-ppo_en|I-B-08 PPO]], [[llm-grpo_en|I-B-09 GRPO]]). Measure reward, language quality on held-back test text, how accurate the values are, memory use and speed. Before claiming any benefit, run **ablations**: switch off the MTP loss, change how the target is updated and change the loss weights, one at a time, to see what each part really contributes.
