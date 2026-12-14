---
title: "I.C.03 位置编码：RoPE 与 YaRN"
unlisted: true
permalink: ai/llm_training/llm_position_encoding_rope_and_yarn_zh
---

[[llm-position-encoding-rope-and-yarn_en|I.C.03 English]] · [[artificial-intelligence/llm-training/architecture/index|I.C.00 模型架构]] · [[llm-training-overview_zh|I.C.01 LLM 训练总览]]

注意力本身不知道 token 的顺序，所以模型要加入位置信息。本篇介绍为什么需要位置信号、常见方法及其限制、旋转位置编码（RoPE）的数学结构和参考实现，以及用来扩展 RoPE 模型上下文窗口的 YaRN。token 与嵌入见 [[llm-tokenizers-and-embeddings_zh|I.C.02 LLM 的分词器与词元嵌入]]。

## 1. 为什么需要位置信息

在没有位置相关信号的**无掩码双向自注意力**中，同步置换输入 token 会使输出按同样方式置换。逐位置前馈网络也保留这种排列等变性。它描述的是输出如何随输入排列变化，并不意味着所有输出向量都相等。

需要注意适用条件：固定的 causal mask 限制每个位置只能看到前缀，任意置换会改变可见关系，因此不能据此断言“没有显式位置编码的自回归模型，对相同词集合一定产生相同预测”。无显式位置编码的因果模型也可能学习位置相关行为；参见 [NoPE 研究](https://arxiv.org/abs/2305.19466)。

显式位置方法提供位置或距离信号，但不同方法的效果和外推能力仍需实验验证。

## 2. 常见方法及其限制

| 方法 | 注入方式 | 注意事项 |
|---|---|---|
| Sinusoidal absolute PE | 将固定的正余弦位置向量加到输入表示上 | 公式可计算任意位置，不等于模型能可靠外推 |
| Learned absolute PE | 查询可训练的位置表 | 超出表范围通常会索引失败；可扩表并继续训练，不必从头训练 |
| Relative position methods | 在注意力中加入与相对距离有关的项 | 有多种实现；不能统一描述为同一种 bias 或同一种性能开销 |
| RoPE | 按位置旋转 query/key 的成对维度 | 点积具有相对位置结构，但不保证无限上下文 |

这些方法是不同的设计选择，不是前一种被彻底淘汰的线性历史。原始 [Transformer](https://arxiv.org/abs/1706.03762) 比较过学习式和正弦位置编码，报告了相近的结果。

## 3. RoPE 的数学结构

设旋转维度 $d$ 为偶数，基数 $b>1$，第 $i$ 对维度的角频率为

$$
\theta_i=b^{-2i/d},\qquad i=0,\ldots,d/2-1.
$$

在位置 $m$，该维度对旋转 $m\theta_i$ **弧度**。通常旋转的是每个 attention head 的 query/key，且可能只旋转部分 head 维度，而不是直接旋转原始 token embedding。

对二维旋转矩阵 $R(\alpha)$，有

$$
(R(m\theta)q)^T(R(n\theta)k)=q^TR((n-m)\theta)k.
$$

因此，在给定未旋转的 $q,k$ 时，位置项通过相对位移进入点积；点积仍然依赖内容。它不是“只由距离决定”的相似度，也不保证随距离单调下降。参见 [RoFormer](https://arxiv.org/abs/2104.09864)。

高频维度对的相位变化较快，低频维度对变化较慢。可以借助秒针和时针来理解这种多尺度信号，但不能把某对维度严格指定为“局部语法”或“全局语义”。增大 $b$ 会降低 $i>0$ 的频率，$i=0$ 的频率仍为 1；这也不保证所有新位置都回到训练中熟悉的相位分布。

## 4. RoPE 的参考实现

以下是单个向量、相邻维度配对的教学实现。某些模型使用 split-half 配对；更换约定时必须同时匹配权重布局。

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

2026-12-11 用 PyTorch 2.15.0（CPU）验证过：对随机的 8 维 $q$ 和 $k$，把它们分别旋转到位置 3 和 7 后的点积，等于旋转到位置 10 和 14 后的点积（位移同为 4）；位置 0 不改变向量。

## 5. YaRN：频率混合与注意力缩放

单纯把所有位置除以扩展倍数 $s$，等价于把所有频率除以 $s$。这会同时改变高频部分承载的局部位置差异。YaRN 根据原训练长度 $L$ 内各频率完成的旋转圈数，保留高频部分、缩放低频部分，并在中间做过渡。

对原始频率 $\theta_i$，圈数为 $L\theta_i/(2\pi)$。对应给定圈数 $r$ 的维度对索引为

$$
i(r)=\frac{d\log(L/(2\pi r))}{2\log b}.
$$

常见设置使用 `beta_fast=32`、`beta_slow=1`。它们是圈数阈值，不能直接拿来作为“波长除以上下文长度”的阈值。下面展示常见的索引 ramp 形式；实际模型的配置和变体应以对应实现为准。参考 [YaRN 论文](https://arxiv.org/html/2309.00071v2)及 [Transformers RoPE 实现](https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/modeling_rope_utils.py)。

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

2026-12-11 用 PyTorch 2.15.0（CPU）验证过：`dim=128`、其余参数取默认值时，第一对维度保持原频率，最后一对维度的频率除以扩展倍数 8。

YaRN 还引入注意力温度调整。常见幅度因子为 $m=1+0.1\log s$；如果同时将旋转后的 $Q,K$ 乘以 $m$，点积会乘以 $m^2$。论文中的温度写法 $\operatorname{softmax}(QK^T/(t\sqrt d))$ 对应 $m=\sqrt{1/t}$。这是一种经验设计，不是严格恢复短上下文分布的定理；扩展后的质量和内存开销仍需评估。
