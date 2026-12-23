---
title: "I-B-03 位置编码"
unlisted: true
permalink: ai/llm_training/llm_position_encoding_rope_and_yarn_zh
---

[[llm-position-encoding-rope-and-yarn_en|I-B-03 English]] · [[artificial-intelligence/llm-training/index|I-B LLM 训练]] · [[llm-training-overview_zh|I-B-01 LLM 训练总览]]

词的顺序很重要：“狗咬人”不等于“人咬狗”。但注意力本身把文字当成一袋没有顺序的 token。所以模型要加上每个 token 在哪个位置的信息。

这一篇先讲为什么需要位置信息，再比较常见的方法和它们的局限。然后用一个参考实现推一遍 **RoPE**（旋转位置编码，rotary position embedding）的数学。最后介绍 **YaRN**：它让 RoPE 模型能处理比训练时更长的文字（更长的 **上下文窗口**，context window）。token 和嵌入见 [[llm-tokenizers-and-embeddings_zh|I-B-02 LLM 的分词器与词元嵌入]]。

## 1. 为什么需要位置信息

假设在一种注意力里，每个 token 都能看到所有其他 token（**无掩码的双向自注意力**），而且不给它任何位置信号。如果你把输入的 token 打乱，输出也会按完全一样的方式被打乱，其他什么都不变。单独处理每个位置的前馈网络也保持这个性质（它叫 **排列等变性**，permutation equivariance）。它描述的是输入被打乱时输出怎么跟着移动，并不是说所有输出都一样。

这里的前提条件很重要。一次写一个 token 的模型会用 **因果掩码**（causal mask）：每个位置只能看它前面的 token。这时打乱顺序会改变每个位置能看到哪些 token。所以不能得出“没有位置编码的文字生成模型，对同一组词总是给出同样的预测”这种结论。这种模型甚至能自己学会区分位置；参见 [NoPE 研究](https://arxiv.org/abs/2305.19466)。

显式的位置方法给模型一个关于位置或距离的信号。每种方法效果怎么样，能不能应付比训练时更长的文字（**外推**，extrapolation），仍然要靠实验来检验。

## 2. 常见方法及其限制

| 方法 | 怎样加入位置 | 注意 |
|---|---|---|
| Sinusoidal absolute PE | 给每个位置加上一组固定的正弦、余弦波形 | 公式对任何位置都能算，但这不代表模型能应付它从没见过的位置 |
| Learned absolute PE | 在一张训练时学出来的表里查每个位置 | 超过表末尾的位置通常根本查不到。可以把表扩大再继续训练，不一定要从头训练 |
| Relative position methods | 在注意力里加上取决于两个 token 相距多远的项 | 有很多版本。不能把它们都说成同一种调整、同样的开销 |
| RoPE | 把 query 和 key 里的成对数字转（旋转）一个取决于位置的角度 | 结果取决于 token 之间的距离，但这不代表模型能处理任意长度的文字 |

注意力用 **点积**（dot product）比较 **query**（这个 token 在找什么）和 **key**（每个其他 token 能提供什么）。点积是一个数，两个向量方向越一致，它就越大。这些方法是不同的设计选择，并不是后一个取代前一个的演进关系。最早的 [Transformer](https://arxiv.org/abs/1706.03762) 论文试过学习式和正弦两种位置编码，结果差不多。

## 3. RoPE 的数学结构

RoPE 把一个向量分成一对对的数，像钟表指针一样转动每一对，转过的角度随 token 的位置增大。每一对按自己的速度转。设旋转的维度数 $d$ 为偶数，基数 $b>1$。第 $i$ 对的速度（角频率）是

$$
\theta_i=b^{-2i/d},\qquad i=0,\ldots,d/2-1.
$$

在位置 $m$，这一对转过 $m\theta_i$ **弧度**。被转动的通常是每个注意力头里的 query 和 key（有时只转其中一部分），而不是 token 嵌入本身。

**为什么只有距离起作用。** 用 $R(\alpha)$ 表示把一对数转过角度 $\alpha$。往回转 $m\theta$、再往前转 $n\theta$，等于转过两者之差；而两边一起转，点积不变：

$$
(R(m\theta)q)^T(R(n\theta)k)=q^TR((n-m)\theta)k.
$$

所以对转动之前固定的 $q$ 和 $k$，位置只通过两个 token 之间的距离 $n-m$ 影响点积。不过点积仍然也取决于内容。它不是一个“只由距离决定”的分数，也不一定随距离变大而稳定变小。参见 [RoFormer](https://arxiv.org/abs/2104.09864)。

快的那些对转得快，慢的转得慢，就像钟表的秒针和时针。它们合起来，在好几种尺度上标出位置。但你不能说某一对负责“附近的语法”，另一对负责“整体意思”。增大 $b$ 会让除第一对（$i=0$）以外的每一对都变慢，第一对的速度保持为 1。这仍然不能保证新的、更远的位置会落在模型训练时习惯的角度上。

## 4. RoPE 的参考实现

这个教学版本转动一个向量，把相邻的数配成一对（第 1 个和第 2 个，第 3 个和第 4 个，依此类推）。有些模型改成前一半和后一半配对（split-half）。如果在两种方式之间切换，模型的权重排列也得跟着对上。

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

2026-12-11 用 PyTorch 2.15.0（CPU）检查过：对随机的 8 个数的 $q$ 和 $k$，把它们转到位置 3 和 7 得到的点积，和转到位置 10 和 14 得到的一样（都相距 4）；位置 0 不改变向量。

## 5. YaRN：频率混合与注意力缩放

假设你想让一个在长度 $L$ 的文字上训练的模型，处理长 $s$ 倍的文字。简单的办法是把每个位置都除以 $s$。这等于把每一对都放慢 $s$ 倍。可是快的那些对原本能分辨相邻位置之间的细小差别，这样一来也被弄模糊了。YaRN 更聪明。它看每一对在原来的训练长度 $L$ 里转了多少整圈。转很多圈的（快的）不动，慢的放慢 $s$ 倍，介于两者之间的取两者的混合。

原始速度为 $\theta_i$ 的一对，在长度 $L$ 里转 $L\theta_i/(2\pi)$ 整圈。把它对 $i$ 解出来，就得到正好转 $r$ 圈的那一对：

$$
i(r)=\frac{d\log(L/(2\pi r))}{2\log b}.
$$

常见设置是 `beta_fast=32` 和 `beta_slow=1`。它们是圈数的界限，不能直接拿来当“波长除以上下文长度”的界限。下面的代码展示常见的形式：按维度对的编号做一个渐变（ramp）。用在真实的模型上时，要以它自己的设置和对应变体的代码为准。参见 [YaRN 论文](https://arxiv.org/html/2309.00071v2)及 [Transformers RoPE 实现](https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/modeling_rope_utils.py)。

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

2026-12-11 用 PyTorch 2.15.0（CPU）检查过：`dim=128`、其余取默认值时，第一对保持原来的速度，最后一对的速度除以倍数 8。

YaRN 还会调整注意力的 **温度**（temperature），它控制注意力集中得有多尖锐。常见的缩放因子是 $m=1+0.1\log s$。如果把转动后的 $Q$ 和 $K$ 都乘以 $m$，点积就乘以 $m^2$。论文把它写成温度的形式 $\operatorname{softmax}(QK^T/(t\sqrt d))$，对应 $m=\sqrt{1/t}$。这个选择来自实验，并不能证明注意力的表现和在短文字上完全一样，所以扩展后的质量和内存开销仍然需要测试。
