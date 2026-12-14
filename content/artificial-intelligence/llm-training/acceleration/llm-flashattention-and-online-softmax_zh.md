---
title: "I.D.01 FlashAttention 与在线 softmax"
unlisted: true
permalink: ai/llm_training/llm_flashattention_and_online_softmax_zh
---

[[llm-flashattention-and-online-softmax_en|I.D.01 English]] · [[artificial-intelligence/llm-training/acceleration/index|I.D.00 GPU 加速]] · [[llm-training-overview_zh|I.C.01 LLM 训练总览]]

注意力要对分数矩阵的每一行做 softmax，朴素实现需要把整行乃至整个注意力矩阵放在内存里。本篇说明如何借助很小的累计摘要逐块计算 softmax（在线 softmax，online softmax），以及 FlashAttention 如何利用同一个恒等式分块（tile）精确地计算注意力。矩阵乘法的运算精度见 [[llm-tensor-cores-and-mixed-precision_zh|I.D.02 Tensor Core 与混合精度]]。

## 1. 数值稳定的 softmax

普通的 softmax 是 $p_i=e^{x_i}/\sum_j e^{x_j}$。直接求指数可能溢出。减去最大值，得到数学上等价的稳定形式

$$
p_i=\frac{e^{x_i-m}}{\ell},\qquad m=\max_j x_j,\quad \ell=\sum_j e^{x_j-m}.
$$

## 2. 在线 softmax：合并块摘要

对于摘要分别为 $(m_A,\ell_A)$ 和 $(m_B,\ell_B)$ 的两个块，用下式合并：

$$
m=\max(m_A,m_B),\qquad
\ell=e^{m_A-m}\ell_A+e^{m_B-m}\ell_B.
$$

块大小为 1 时就是标量的在线 softmax；更大的块则是分块在线 softmax。对每一行独立地应用同一递推式，就得到批量的在线 softmax。下面的实现把这几种情况合在一起：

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

2026-12-11 用 PyTorch 2.15.0（CPU）运行过这个例子，断言通过。

函数的最后一行会再次读取 logits：仅凭归一化摘要，无法输出全部 softmax 概率。这个例子刻意不处理 `-inf` 掩码；生产环境中的注意力内核必须能处理被掩码的块和整行被掩码的情况，而不去计算未定义的表达式 `-inf - (-inf)`。

## 3. 从 softmax 摘要到注意力

对于注意力，还要维护一个加权的分子：

$$
u_A=\sum_{j\in A}e^{x_j-m_A}v_j,\qquad
u=e^{m_A-m}u_A+e^{m_B-m}u_B,\qquad o=u/\ell.
$$

这样就可以分块计算 $\operatorname{softmax}(QK^T/\sqrt{d})V$，而不必把完整的注意力矩阵存进高带宽内存（HBM）。[FlashAttention](https://arxiv.org/abs/2205.14135) 采用这种结构，配合感知硬件的分块方式，并在反向传播中重新计算。从数学上讲，它精确地计算稠密注意力，只有浮点误差上的差别；它并不会把稠密注意力的二次方计算量变成线性注意力。上面的 Python 例子演示的是归一化恒等式，而不是一个快速的 GPU 内核。
