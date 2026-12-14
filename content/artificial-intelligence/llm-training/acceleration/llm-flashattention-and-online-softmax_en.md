---
title: "I.D.01 FlashAttention and Online Softmax"
permalink: ai/llm_training/llm_flashattention_and_online_softmax_en
---

[[llm-flashattention-and-online-softmax_zh|I.D.01 中文版]] · [[artificial-intelligence/llm-training/acceleration/index|I.D.00 GPU acceleration]] · [[llm-training-overview_en|I.C.01 LLM Training Overview]]

Attention applies a softmax to each row of scores, and a naive implementation needs the whole row, and the whole attention matrix, in memory. This note shows how softmax can be computed block by block from small running summaries (online softmax), and how the same identity lets FlashAttention compute exact attention in tiles. The arithmetic precision of the matrix products is covered in [[llm-tensor-cores-and-mixed-precision_en|I.D.02 Tensor Cores and Mixed Precision]].

## 1. Stable softmax

Ordinary softmax is $p_i=e^{x_i}/\sum_j e^{x_j}$. Exponentiating directly can overflow. Subtracting the maximum gives the mathematically equivalent stable form

$$
p_i=\frac{e^{x_i-m}}{\ell},\qquad m=\max_j x_j,\quad \ell=\sum_j e^{x_j-m}.
$$

## 2. Online softmax: merging block summaries

For two blocks with summaries $(m_A,\ell_A)$ and $(m_B,\ell_B)$, merge them using

$$
m=\max(m_A,m_B),\qquad
\ell=e^{m_A-m}\ell_A+e^{m_B-m}\ell_B.
$$

A block of size one gives scalar online softmax; larger blocks give block online softmax. Applying the same recurrence independently along each row gives batched online softmax. This implementation combines those cases:

```python
import torch

def block_softmax(x, block_size=3):
    """Educational two-pass softmax over the last axis of finite float input."""
    if x.ndim == 0 or x.shape[-1] == 0 or block_size <= 0:
        raise ValueError("Expected a nonempty last axis and positive block size")
    if not x.is_floating_point() or not torch.isfinite(x).all():
        raise ValueError("This example requires finite floating-point inputs")
    work = x.double() if x.dtype == torch.float64 else x.float()
    maximum = normalizer = None
    for block in work.split(block_size, dim=-1):
        block_max = block.amax(dim=-1, keepdim=True)
        block_sum = (block - block_max).exp().sum(dim=-1, keepdim=True)
        if maximum is None:
            maximum, normalizer = block_max, block_sum
        else:
            merged_max = torch.maximum(maximum, block_max)
            normalizer = (normalizer * (maximum - merged_max).exp()
                          + block_sum * (block_max - merged_max).exp())
            maximum = merged_max
    return (work - maximum).exp() / normalizer

x = torch.tensor([-0.3, 0.2, 0.5, 0.7, 0.1, 0.8])
assert torch.allclose(block_softmax(x), torch.softmax(x, dim=-1))
```

The example was run with PyTorch 2.15.0 (CPU) on 2026-12-11; the assertion passes.

The final line of the function revisits the logits: a normalization summary alone cannot emit all softmax probabilities. This example deliberately excludes `-inf` masks; production attention kernels must handle masked tiles and fully masked rows without evaluating the undefined expression `-inf - (-inf)`.

## 3. From softmax summaries to attention

For attention, also maintain a weighted numerator:

$$
u_A=\sum_{j\in A}e^{x_j-m_A}v_j,\qquad
u=e^{m_A-m}u_A+e^{m_B-m}u_B,\qquad o=u/\ell.
$$

This allows tiled computation of $\operatorname{softmax}(QK^T/\sqrt{d})V$ without storing the full attention matrix in high-bandwidth memory. [FlashAttention](https://arxiv.org/abs/2205.14135) uses this structure with hardware-aware tiling and recomputation in the backward pass. In mathematical terms it computes dense attention exactly, up to floating-point differences; it does not turn the quadratic arithmetic of dense attention into linear attention. The Python example demonstrates the normalization identity, not a fast GPU kernel.
