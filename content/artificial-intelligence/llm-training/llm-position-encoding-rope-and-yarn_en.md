---
title: "I-B-03 Position Encoding"
permalink: ai/llm_training/llm_position_encoding_rope_and_yarn_en
---

[[llm-position-encoding-rope-and-yarn_zh|I-B-03 中文版]] · [[artificial-intelligence/llm-training/index|I-B LLM training]] · [[llm-training-overview_en|I-B-01 LLM Training Overview]]

Word order matters: "dog bites man" isn't "man bites dog". But attention, on its own, treats the text like a bag of tokens with no order. So models add information about where each token sits.

This page explains why that's needed, compares the common methods and their limits, works through the maths of **RoPE** (rotary position embedding) with a reference implementation, and covers **YaRN**, which lets a RoPE model handle longer texts than it was trained on (a longer **context window**). Tokens and embeddings are covered in [[llm-tokenizers-and-embeddings_en|I-B-02 Tokenizers and Token Embeddings]].

## 1. Why position information is needed

Take attention where every token can see every other token (**unmasked, bidirectional self-attention**) and give it no position signal. If you shuffle the input tokens, the outputs come out shuffled in exactly the same way, and nothing else changes. The feed-forward network, which handles each position on its own, keeps this property too (it's called **permutation equivariance**). It describes how the outputs move when the inputs are shuffled. It doesn't mean all the outputs are the same.

The conditions matter here. A model that writes text one token at a time uses a **causal mask**: each position may only look at the tokens before it. Shuffling then changes which tokens each position can see. So you can't conclude that "a text-writing model without position encoding always predicts the same thing for the same set of words". Such a model can even learn to tell positions apart by itself; see the [NoPE study](https://arxiv.org/abs/2305.19466).

Explicit position methods give the model a signal for position or distance. How well each one works, and how well it copes with texts longer than it was trained on (**extrapolation**), still has to be tested.

## 2. Common methods and their limits

| Method | How position is injected | Caveat |
|---|---|---|
| Sinusoidal absolute PE | Adds a fixed pattern of sine and cosine waves for each position to the input | The formula works for any position, but that doesn't mean the model copes well with positions it never saw |
| Learned absolute PE | Looks up each position in a table that's learned during training | Positions past the end of the table usually can't be looked up at all. The table can be extended and training continued, not necessarily from scratch |
| Relative position methods | Add terms inside attention that depend on how far apart two tokens are | There are many versions. They can't all be described as one kind of adjustment with one cost |
| RoPE | Turns (rotates) pairs of numbers in the query and key by an angle that depends on position | The result depends on the distance between tokens, but that doesn't mean the model handles any text length |

Attention compares a **query** (what this token is looking for) with a **key** (what each other token offers) using a **dot product**, a single number that's large when the two point the same way. These methods are different design choices, not a story where each one replaced the one before. The original [Transformer](https://arxiv.org/abs/1706.03762) paper tried both learned and sinusoidal position encodings and got similar results.

## 3. The mathematics of RoPE

RoPE splits a vector into pairs of numbers and turns each pair like a clock hand, by an angle that grows with the token's position. Each pair turns at its own speed. Let the number of rotated dimensions $d$ be even and the base $b>1$. The speed (angular frequency) of pair $i$ is

$$
\theta_i=b^{-2i/d},\qquad i=0,\ldots,d/2-1.
$$

At position $m$, this pair is turned by $m\theta_i$ **radians**. What gets turned is usually the query and key of each attention head, sometimes only part of them, not the token embedding itself.

**Why only the distance matters.** Write $R(\alpha)$ for turning a pair by the angle $\alpha$. Turning back by $m\theta$ and forward by $n\theta$ is the same as turning by the difference, and a dot product doesn't change if you turn both sides together:

$$
(R(m\theta)q)^T(R(n\theta)k)=q^TR((n-m)\theta)k.
$$

So, for a given $q$ and $k$ before turning, position only affects the dot product through the distance $n-m$ between the two tokens. The dot product still depends on the content as well. It isn't a score "set only by distance", and it doesn't have to shrink steadily as the distance grows. See [RoFormer](https://arxiv.org/abs/2104.09864).

Fast pairs turn quickly, slow pairs slowly, like the second hand and the hour hand of a clock. Together they mark position at several scales. But you can't say that one pair handles "nearby grammar" and another "overall meaning". Raising $b$ slows down every pair except the first ($i=0$), whose speed stays 1. That still doesn't guarantee that new, longer positions land on angles the model got used to during training.

## 4. A reference implementation of RoPE

This teaching version turns one vector, pairing neighbouring numbers (1st with 2nd, 3rd with 4th, and so on). Some models pair the first half with the second half instead. If you switch between the two, the model's weights have to be laid out to match.

```python
import torch

def rope_vector(x, position, base=10000.0):
    if x.ndim != 1 or x.numel() == 0 or x.numel() % 2:
        raise ValueError("Expected a nonempty vector with even width")
    if not x.is_floating_point() or base <= 1:
        raise ValueError("Expected floating-point input and base > 1")
    pairs = x.reshape(-1, 2)
    frequencies = base ** (-torch.arange(
        0, x.numel(), 2, device=x.device, dtype=x.dtype
    ) / x.numel())
    angle = position * frequencies
    c, s = angle.cos(), angle.sin()
    return torch.stack((pairs[:, 0] * c - pairs[:, 1] * s,
                        pairs[:, 0] * s + pairs[:, 1] * c), dim=-1).flatten()
```

Checked with PyTorch 2.15.0 (CPU) on 2026-12-11: for random 8-number $q$ and $k$, turning them to positions 3 and 7 gives the same dot product as positions 10 and 14 (both 4 apart), and position 0 leaves a vector unchanged.

## 5. YaRN: blending frequencies and scaling attention

Say you want a model trained on texts of length $L$ to handle texts $s$ times longer. The simple trick is to divide every position by $s$. That's the same as slowing every pair down by $s$, and it also blurs the small differences between nearby positions that the fast pairs carry. YaRN is smarter. It looks at how many full turns each pair makes within the original training length $L$. Pairs that turn many times (fast ones) are left alone, slow pairs are slowed down by $s$, and pairs in between get a blend of the two.

A pair with original speed $\theta_i$ makes $L\theta_i/(2\pi)$ full turns within length $L$. Solving that for $i$ gives the pair that makes exactly $r$ turns:

$$
i(r)=\frac{d\log(L/(2\pi r))}{2\log b}.
$$

Common settings are `beta_fast=32` and `beta_slow=1`. They're limits on the number of turns. You can't use them directly as limits on "wavelength divided by context length". The code below shows the usual form, a ramp over the pair index. For a real model, follow its own settings and the code for its exact variant. See the [YaRN paper](https://arxiv.org/html/2309.00071v2) and the [Transformers RoPE implementation](https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/modeling_rope_utils.py).

```python
import math
import torch

def yarn_frequencies(dim, base=10000.0, length=4096, factor=8.0,
                     beta_fast=32.0, beta_slow=1.0):
    if dim <= 0 or dim % 2 or base <= 1 or length <= 0 or factor < 1:
        raise ValueError("Invalid rotary dimension, base, length, or factor")
    if not 0 < beta_slow < beta_fast:
        raise ValueError("Expected 0 < beta_slow < beta_fast")

    def correction_index(rotations):
        return dim * math.log(length / (2 * math.pi * rotations)) / (2 * math.log(base))

    low = max(0, math.floor(correction_index(beta_fast)))
    high = min(dim - 1, math.ceil(correction_index(beta_slow)))
    pair_index = torch.arange(dim // 2, dtype=torch.float64)
    blend = ((pair_index - low) / max(high - low, 0.001)).clamp(0, 1)
    original = base ** (-2 * pair_index / dim)
    return original * (1 - blend) + (original / factor) * blend
```

Checked with PyTorch 2.15.0 (CPU) on 2026-12-11: with `dim=128` and the defaults, the first pair keeps its original speed and the last pair's speed is divided by the factor 8.

YaRN also adjusts the attention **temperature**, which controls how sharply attention focuses. A common scaling factor is $m=1+0.1\log s$. If the turned $Q$ and $K$ are both multiplied by $m$, the dot product is multiplied by $m^2$. The paper writes this as a temperature, $\operatorname{softmax}(QK^T/(t\sqrt d))$, which matches $m=\sqrt{1/t}$. This choice comes from experiments. It isn't a proof that attention behaves exactly as it did on short texts, so the quality and the memory cost after extending still have to be tested.
