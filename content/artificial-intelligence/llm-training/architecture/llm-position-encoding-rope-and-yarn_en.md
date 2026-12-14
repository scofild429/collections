---
title: "I.C.03 Position Encoding: RoPE and YaRN"
permalink: ai/llm_training/llm_position_encoding_rope_and_yarn_en
---

[[llm-position-encoding-rope-and-yarn_zh|I.C.03 中文版]] · [[artificial-intelligence/llm-training/architecture/index|I.C.00 Model architecture]] · [[llm-training-overview_en|I.C.01 LLM Training Overview]]

Attention by itself does not know the order of tokens, so models add position information. This note covers why position signals are needed, the common methods and their limits, the mathematics of rotary position embedding (RoPE) with a reference implementation, and YaRN, which extends the context window of a RoPE model. Tokens and embeddings are covered in [[llm-tokenizers-and-embeddings_en|I.C.02 Tokenizers and Token Embeddings]].

## 1. Why position information is needed

In **unmasked bidirectional self-attention** without position-dependent signals, permuting the input tokens permutes the outputs in the same way. The position-wise feed-forward network preserves this permutation equivariance too. It describes how the outputs change when the inputs are permuted; it does not mean that all output vectors are equal.

Mind the conditions. A fixed causal mask restricts each position to its prefix, and an arbitrary permutation changes which tokens each position can see. So one cannot conclude that "an autoregressive model without explicit position encoding always makes the same prediction for the same set of words". A causal model without explicit position encoding can also learn position-dependent behavior; see the [NoPE study](https://arxiv.org/abs/2305.19466).

Explicit position methods provide a signal of position or distance, but how well each method works, and how well it extrapolates, still has to be tested by experiment.

## 2. Common methods and their limits

| Method | How position is injected | Caveat |
|---|---|---|
| Sinusoidal absolute PE | Adds fixed sine and cosine position vectors to the input representation | The formula can compute any position; that does not mean the model extrapolates reliably |
| Learned absolute PE | Looks up a trainable position table | Positions beyond the table usually fail to index; the table can be extended and training continued, not necessarily from scratch |
| Relative position methods | Add terms that depend on the relative distance inside attention | Many implementations; they cannot all be described as one kind of bias with one performance cost |
| RoPE | Rotates pairs of query and key dimensions according to position | The dot product has a relative-position structure, but this does not guarantee unlimited context |

These methods are different design choices, not a linear history in which each one made the previous one obsolete. The original [Transformer](https://arxiv.org/abs/1706.03762) compared learned and sinusoidal position encodings and reported similar results.

## 3. The mathematics of RoPE

Let the rotated dimension $d$ be even and the base $b>1$. The angular frequency of the $i$-th pair of dimensions is

$$
\theta_i=b^{-2i/d},\qquad i=0,\ldots,d/2-1.
$$

At position $m$, this pair is rotated by $m\theta_i$ **radians**. What is usually rotated is the query and key of each attention head, possibly only some of the head dimensions, not the raw token embedding.

For the two-dimensional rotation matrix $R(\alpha)$,

$$
(R(m\theta)q)^T(R(n\theta)k)=q^TR((n-m)\theta)k.
$$

So, for given unrotated $q$ and $k$, position enters the dot product through the relative offset, while the dot product still depends on the content. It is not a similarity "determined only by distance", and it is not guaranteed to decrease monotonically with distance. See [RoFormer](https://arxiv.org/abs/2104.09864).

High-frequency pairs change phase quickly, low-frequency pairs slowly. The second hand and the hour hand of a clock are a useful picture of these multi-scale signals, but no pair can be strictly assigned to "local syntax" or "global semantics". Increasing $b$ lowers the frequencies for $i>0$, while the frequency for $i=0$ stays 1. This also does not guarantee that every new position falls back into the phase distribution familiar from training.

## 4. A reference implementation of RoPE

The following teaching implementation rotates one vector, with adjacent dimensions paired. Some models pair the dimensions split-half instead; when you switch conventions, the weight layout must match.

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

Checked with PyTorch 2.15.0 (CPU) on 2026-12-11: for random 8-dimensional $q$ and $k$, the dot product after rotating them to positions 3 and 7 equals the dot product for positions 10 and 14 (the same offset of 4), and position 0 leaves a vector unchanged.

## 5. YaRN: blending frequencies and scaling attention

Simply dividing all positions by the extension factor $s$ is equivalent to dividing all frequencies by $s$. That also changes the local position differences that the high frequencies carry. YaRN instead looks at how many full rotations each frequency completes within the original training length $L$: it keeps the high frequencies, scales the low frequencies, and blends between the two.

For an original frequency $\theta_i$, the number of rotations is $L\theta_i/(2\pi)$. The index of the dimension pair that completes a given number of rotations $r$ is

$$
i(r)=\frac{d\log(L/(2\pi r))}{2\log b}.
$$

Common settings use `beta_fast=32` and `beta_slow=1`. They are thresholds on the number of rotations; they cannot be used directly as thresholds on "wavelength divided by context length". The code below shows the common index-ramp form; for a real model, follow its configuration and the implementation of its variant. See the [YaRN paper](https://arxiv.org/html/2309.00071v2) and the [Transformers RoPE implementation](https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/modeling_rope_utils.py).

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

Checked with PyTorch 2.15.0 (CPU) on 2026-12-11: with `dim=128` and the defaults, the first pair keeps its original frequency and the last pair's frequency is divided by the factor 8.

YaRN also adjusts the attention temperature. A common magnitude factor is $m=1+0.1\log s$; if the rotated $Q$ and $K$ are both multiplied by $m$, the dot product is multiplied by $m^2$. The paper's temperature form $\operatorname{softmax}(QK^T/(t\sqrt d))$ corresponds to $m=\sqrt{1/t}$. This is an empirical design, not a theorem that exactly restores the short-context distribution; the quality and memory cost after extension still have to be evaluated.
