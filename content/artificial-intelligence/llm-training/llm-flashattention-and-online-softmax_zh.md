---
title: "I-B-06 FlashAttention"
unlisted: true
permalink: ai/llm_training/llm_flashattention_and_online_softmax_zh
---

[[llm-flashattention-and-online-softmax_en|I-B-06 English]] · [[artificial-intelligence/llm-training/index|I-B LLM 训练]] · [[llm-training-overview_zh|I-B-01 LLM 训练总览]]

注意力给每个 token 算一行分数，这一行里每个其他 token 各对应一个分数。**softmax** 把每一行分数变成一组权重，它们都是正数，加起来等于 1。最简单的做法要把整行分数一次全部放进内存，实际上就是整张分数表（注意力矩阵）。文本一长，这张表就大得吓人。

这一篇讲怎么一块一块地算 softmax，只需要记住几个累计的数（**在线 softmax**，online softmax），以及同样的技巧怎样让 **FlashAttention** 按小块（tile）算出完全相同的注意力。底层乘法的精度见 [[llm-tensor-cores-and-mixed-precision_zh|I-B-07 Tensor Core 与混合精度]]。

## 1. 数值稳定的 softmax

普通的 softmax 是 $p_i=e^{x_i}/\sum_j e^{x_j}$。分数一大，$e^{x}$ 就大到电脑存不下（**溢出**，overflow）。办法是先把每个分数都减去最大的那个分数。答案完全不变，因为多出来的因子在分子和分母里抵消了；而且这样数字始终很小：

$$
p_i=\frac{e^{x_i-m}}{\ell},\qquad m=\max_j x_j,\quad \ell=\sum_j e^{x_j-m}.
$$

## 2. 在线 softmax：合并块摘要

把一行分成几块。每一块只记两个数：它最大的分数 $m$，以及它的和 $\ell$（来自上面的公式）。两块的摘要分别是 $(m_A,\ell_A)$ 和 $(m_B,\ell_B)$，它们可以合并成一个摘要。每个和都要按新的、共同的最大值重新缩放：

$$
m=\max(m_A,m_B),\qquad
\ell=e^{m_A-m}\ell_A+e^{m_B-m}\ell_B.
$$

每块只有一个分数时，就是普通的在线 softmax。块更大时，就是分块在线 softmax。同时对每一行都这么做，就是批量的版本。下面的代码三种情况都能处理：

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

我在 2026-12-11 用 PyTorch 2.15.0（CPU）运行过这个例子，检查通过。

函数的最后一行会把分数再读一遍：光靠那两个摘要数字，没法得出每一个权重。这个例子故意不处理 `-inf` 分数（它们用来遮住某个位置不该看到的 token）。真正的注意力代码必须处理被遮住的块，以及整行都被遮住的情况，而且永远不能去算没有意义的 `-inf - (-inf)`。

## 3. 从 softmax 摘要到注意力

对于注意力，光有权重还不够：你需要的是 **值**（value）向量 $v_j$ 的加权平均。所以每一块还要保存一个累计的加权和，在合并块时用同样的方式重新缩放：

$$
u_A=\sum_{j\in A}e^{x_j-m_A}v_j,\qquad
u=e^{m_A-m}u_A+e^{m_B-m}u_B,\qquad o=u/\ell.
$$

这样就可以一块一块地算 $\operatorname{softmax}(QK^T/\sqrt{d})V$，完全不用把整张注意力表存进 GPU 的主内存（高带宽内存，HBM）。[FlashAttention](https://arxiv.org/abs/2205.14135) 就建立在这个基础上。它把块的大小调到正好放进 GPU 芯片上那块小而快的内存，训练时还会把一些值重新算一遍，而不是存起来。从数学上讲，它算出的注意力完全一样，只有极小的舍入差别。它并不减少计算量，计算量仍然随文本长度的平方增长。上面的 Python 例子只演示这个数学技巧，并不是一个快速的 GPU 程序。
