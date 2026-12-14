---
title: "I-B-02 词元与嵌入"
unlisted: true
permalink: ai/llm_training/llm_tokenizers_and_embeddings_zh
---

[[llm-tokenizers-and-embeddings_en|I-B-02 English]] · [[artificial-intelligence/llm-training/index|I-B LLM 训练]] · [[llm-training-overview_zh|I-B-01 LLM 训练总览]]

语言模型从不直接看到文本：分词器（tokenizer）把文本变成整数 ID，嵌入表（embedding table）再把每个 ID 变成一个向量。本篇介绍如何训练 BPE 分词器、词表大小的取舍、从文本到模型输入的张量形状、嵌入表在什么时候参与训练，以及嵌入宽度与模型宽度和计算量的关系。位置信息另外加入，见 [[llm-position-encoding-rope-and-yarn_zh|I-B-03 位置编码：RoPE 与 YaRN]]。

```mermaid
flowchart LR
    T["文本"] --> K["分词器"]
    K -->|"ID [B, N]"| E["嵌入表 E：V × d_emb"]
    E -->|"向量 [B, N, d_emb]"| M["Transformer 块"]
```

## 1. 训练 BPE 分词器

**字节对编码**（Byte Pair Encoding，BPE）在训练语料中反复合并高频的相邻单元，从而构建词表。起始单元取决于实现：基于字符的 BPE 从字符开始，字节级 BPE 则从 256 个可能字节值的某种表示开始。规范化、预分词边界、特殊 token 和停止条件也会影响最终的词表。

分词器通常在语言模型训练之前训练或选定，之后保持不变。也可以扩展词表，但这同时需要更新模型的输入嵌入和输出词表投影。BPE 只是分词器的一种；WordPiece 和 Unigram 是其他选择。参见 [Tokenizers 组件文档](https://huggingface.co/docs/tokenizers/en/components)。

## 2. 词表大小的取舍

| 选择 | 典型取舍 |
|---|---|
| 较小的词表 | 嵌入矩阵和输出矩阵更小，但 token 序列往往更长 |
| 较大的词表 | 序列往往更短，但嵌入矩阵和输出矩阵更大，每个位置的 logits 也更多 |
| 不同的训练语料 | 即使词表大小相同，token 的覆盖范围和切分方式也会不同 |

更大的词表并不保证推理更快：序列长度、输出投影的开销、硬件和语言分布都有影响。字节覆盖可以让可表示的输入不出现未知 token，但 token ID 不一定等于原始字节值。规范化可能改变文本，因此能否精确还原原文，是需要针对具体分词器测试的性质，而不是普遍保证。

## 3. 从文本到模型输入

设词表大小为 $V$，批大小为 $B$，序列长度为 $N$，嵌入宽度为 $d_{emb}$：

1. 分词把文本映射为整数 ID，形状为 `[N]`，组成批次后为 `[B, N]`。
2. 嵌入表 $E\in\mathbb R^{V\times d_{emb}}$ 为每个 ID 取出一行。
3. 得到的张量形状为 `[N, d_emb]` 或 `[B, N, d_emb]`。

分词通常在 CPU 上运行，模型计算在加速器上运行，但这只是实现上的选择。重复出现的 token 复用同一行；ID 标识的是词表条目，而不是每一次出现。

这些逐 token 的行并不是检索中用的句子嵌入；句子嵌入用一个向量描述整段文本，见 [[embeddings-and-semantic-similarity_zh|I-D-01 语义相似度]]。

同一个线性变换在每个位置上独立地应用：

$$
[N,d_{model}][d_{model},d_{out}]=[N,d_{out}].
$$

这种共享计算使模型能处理不同长度的序列，但并不提供无限的上下文：位置处理方式、训练数据分布、注意力开销、KV cache 大小和实现上的限制，仍然制约可用的长度。

## 4. 嵌入什么时候参与训练

| 训练阶段 | 嵌入可能的处理方式 |
|---|---|
| 预训练 | 通常与模型一起训练 |
| 继续预训练 | 通常可训练；扩展词表是可选的 |
| 监督微调（SFT） | 全参数微调时可训练；只训练适配器的方案中常被冻结 |
| RLHF 或 DPO | 可训练也可冻结，取决于具体方案 |

冻结嵌入并不是解决奖励投机（reward hacking）或遗忘的通用办法。这些问题还取决于目标函数、数据、优化过程以及模型的其余部分。

对于单纯的嵌入查表，重复 ID 的梯度会累加到同一行。下面的例子中，第 1 行的梯度是 `[2, 2, 2]`，第 4 行是 `[1, 1, 1]`，其他行为零：

```python
import torch

embedding = torch.nn.Embedding(6, 3)
ids = torch.tensor([1, 4, 1])
embedding(ids).sum().backward()
assert torch.equal(embedding.weight.grad[1], torch.full((3,), 2.0))
```

2026-12-11 用 PyTorch 2.15.0（CPU）运行过这个例子，断言通过。

PyTorch 默认以稠密形式表示这个梯度；`sparse=True` 是需要显式指定的选项，并且对优化器有限制。与输出层绑定（tied）的权重还会通过词表投影得到梯度。即使查表梯度为零，只要启用了动量或权重衰减，参数仍可能改变。参见 [Embedding 文档](https://docs.pytorch.org/docs/2.14/generated/torch.nn.Embedding.html)。

## 5. 嵌入宽度、模型宽度与计算量

| 符号 | 含义 |
|---|---|
| $d_{emb}$ | 词元嵌入表中每一行的宽度 |
| $d_{model}$ | Transformer 残差流的宽度 |
| $d_{ff}$ | 前馈网络内部的中间宽度 |
| $d_{head}$ | 一个注意力头的宽度；不一定等于嵌入宽度 |

许多 Transformer 使用 $d_{emb}=d_{model}$。每次残差相加都要求形状一致，但较小的嵌入可以在进入各个块之前一次性投影到残差宽度，并不需要在每个残差连接处都额外投影。

宽度一致时，输入与输出直接共享权重最简单。因子分解的设计可以借助额外的投影，让较小的嵌入表也能共享权重。加上输入投影后，嵌入部分的参数量变为

$$
Vd_{emb}+d_{emb}d_{model}
$$

而不是 $Vd_{model}$。[ALBERT](https://arxiv.org/abs/1909.11942) 就是因子分解嵌入参数化的一个例子。作为假设性的规模计算，一个有 128,000 个条目、宽度为 12,288 的未分解嵌入表有 $128{,}000\times12{,}288=1{,}572{,}864{,}000$ 个参数；这并不是在描述某个具体模型的词表配置。

嵌入查表往往很依赖内存带宽。大型矩阵乘法可能受算力限制，但小批量的自回归解码也可能受带宽限制。分片和通信开销取决于划分方案、批大小和硬件；嵌入层本身并不要求某种特定的集合通信操作或分布式分片。
