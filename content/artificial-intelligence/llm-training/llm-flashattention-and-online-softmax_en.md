---
title: "I-B-06 FlashAttention"
permalink: ai/llm_training/llm_flashattention_and_online_softmax_en
---

[[llm-flashattention-and-online-softmax_zh|I-B-06 中文版]] · [[artificial-intelligence/llm-training/index|I-B LLM training]] · [[llm-training-overview_en|I-B-01 LLM Training Overview]]

Attention gives each token a row of scores, one for every other token. **Softmax** turns each row of scores into weights that are all positive and add up to 1. Done the simple way, that needs the whole row, and in fact the whole table of scores (the attention matrix), in memory at once. For long texts the table gets huge.

This page shows how softmax can be worked out piece by piece, keeping only a couple of running numbers (**online softmax**), and how the same trick lets **FlashAttention** compute exactly the same attention in small tiles. How precise the underlying multiplications are is covered in [[llm-tensor-cores-and-mixed-precision_en|I-B-07 Tensor Cores and Mixed Precision]].

## 1. Stable softmax

Ordinary softmax is $p_i=e^{x_i}/\sum_j e^{x_j}$. For large scores, $e^{x}$ gets too big for the computer to store (it **overflows**). Subtracting the largest score from every score first gives exactly the same answer, because the extra factor cancels out above and below the line, and keeps the numbers small:

$$
p_i=\frac{e^{x_i-m}}{\ell},\qquad m=\max_j x_j,\quad \ell=\sum_j e^{x_j-m}.
$$

## 2. Online softmax: merging block summaries

Split a row into blocks. For each block, keep just two numbers: its largest score $m$ and its sum $\ell$ (from the formula above). Two blocks with summaries $(m_A,\ell_A)$ and $(m_B,\ell_B)$ can be merged into one summary. Each sum is re-scaled to the new, shared maximum:

$$
m=\max(m_A,m_B),\qquad
\ell=e^{m_A-m}\ell_A+e^{m_B-m}\ell_B.
$$

With blocks of one score each, this is plain online softmax. With bigger blocks, it's block online softmax. Doing the same for every row at once gives the batched version. This code handles all three:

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

I ran the example with PyTorch 2.15.0 (CPU) on 2026-12-11, and the check passes.

The last line of the function goes over the scores a second time: the two summary numbers alone can't produce every weight. The example leaves out `-inf` scores on purpose (they're used to hide tokens a position mustn't see). Real attention code has to handle hidden tiles and rows where everything is hidden, without ever computing the meaningless `-inf - (-inf)`.

## 3. From softmax summaries to attention

For attention, you need more than the weights: you need the weighted average of the **value** vectors $v_j$. So each block also keeps a running weighted sum, which is re-scaled in the same way when blocks merge:

$$
u_A=\sum_{j\in A}e^{x_j-m_A}v_j,\qquad
u=e^{m_A-m}u_A+e^{m_B-m}u_B,\qquad o=u/\ell.
$$

That way, $\operatorname{softmax}(QK^T/\sqrt{d})V$ can be computed tile by tile, without ever storing the full attention table in the GPU's main memory (high-bandwidth memory). [FlashAttention](https://arxiv.org/abs/2205.14135) builds on this. It sizes the tiles to fit the GPU's small, fast on-chip memory, and during training it recomputes some values instead of storing them. Mathematically it gives exactly the same attention, apart from tiny rounding differences. It doesn't reduce the amount of arithmetic, which still grows with the square of the text length. The Python example only shows the maths trick, not a fast GPU program.
