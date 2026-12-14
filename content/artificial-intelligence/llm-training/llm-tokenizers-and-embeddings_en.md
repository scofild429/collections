---
title: "I-B-02 Tokens and Embeddings"
permalink: ai/llm_training/llm_tokenizers_and_embeddings_en
---

[[llm-tokenizers-and-embeddings_zh|I-B-02 中文版]] · [[artificial-intelligence/llm-training/index|I-B LLM training]] · [[llm-training-overview_en|I-B-01 LLM Training Overview]]

A language model never sees text: a tokenizer turns text into integer IDs, and an embedding table turns each ID into a vector. This note covers training a BPE tokenizer, the trade-offs of vocabulary size, the tensor shapes from text to model input, when the embedding table is trained, and how the embedding width relates to the model width and to compute. Position information is added separately, see [[llm-position-encoding-rope-and-yarn_en|I-B-03 Position Encoding: RoPE and YaRN]].

```mermaid
flowchart LR
    T["Text"] --> K["Tokenizer"]
    K -->|"IDs [B, N]"| E["Embedding table E: V × d_emb"]
    E -->|"vectors [B, N, d_emb]"| M["Transformer blocks"]
```

## 1. Training a BPE tokenizer

**Byte Pair Encoding (BPE)** builds a vocabulary by repeatedly merging frequent adjacent units in a training corpus. The starting units depend on the implementation: characters for character-based BPE, or a representation of the 256 possible byte values for byte-level BPE. Normalization, pre-tokenization boundaries, special tokens and stopping criteria also affect the resulting vocabulary.

A tokenizer is usually trained or selected before language-model training and then kept fixed. Vocabulary extension is possible, but it also requires updating the model's input embeddings and output vocabulary projection. BPE is one tokenizer family; WordPiece and Unigram are other choices. See the [Tokenizers component documentation](https://huggingface.co/docs/tokenizers/en/components).

## 2. Vocabulary size trade-offs

| Choice | Typical trade-off |
|---|---|
| Smaller vocabulary | Smaller embedding and output matrices, but often longer token sequences |
| Larger vocabulary | Often shorter sequences, but larger embedding and output matrices and more logits per position |
| Different training corpus | Different token coverage and segmentation, even at the same vocabulary size |

A larger vocabulary does not guarantee faster inference: sequence length, output projection cost, hardware and language distribution all matter. Byte coverage can avoid unknown tokens for representable input, but token IDs need not equal raw byte values. Normalization may change text, so exact round-trip recovery is a property to test for a specific tokenizer, not a universal guarantee.

## 3. From text to model input

For vocabulary size $V$, batch size $B$, sequence length $N$ and embedding width $d_{emb}$:

1. Tokenization maps text to integer IDs, shaped `[N]`, or `[B, N]` after batching.
2. An embedding table $E\in\mathbb R^{V\times d_{emb}}$ gathers one row per ID.
3. The resulting tensor has shape `[N, d_emb]` or `[B, N, d_emb]`.

Tokenization commonly runs on the CPU and model computation on an accelerator, but this is an implementation choice. Repeated tokens reuse the same row; IDs identify vocabulary entries, not unique occurrences.

These per-token rows are not the sentence embeddings used for search, where one vector describes a whole text; see [[embeddings-and-semantic-similarity_en|I-D-01 Semantic Similarity]].

The same linear transformation is applied independently at each position:

$$
[N,d_{model}][d_{model},d_{out}]=[N,d_{out}].
$$

This shared computation supports variable sequence lengths. It does not provide unlimited context: position handling, the training distribution, attention cost, KV-cache size and implementation limits still constrain the usable length.

## 4. When embeddings are trainable

| Training phase | Possible embedding treatment |
|---|---|
| Pretraining | Usually trained along with the model |
| Continued pretraining | Usually trainable; vocabulary extension is optional |
| Supervised fine-tuning (SFT) | Trainable in full fine-tuning, often frozen in adapter-only recipes |
| RLHF or DPO | Either trainable or frozen, depending on the recipe |

Freezing embeddings is not a general solution to reward hacking or forgetting. These depend on the objective, the data, the optimization and the rest of the model as well.

For a pure embedding lookup, gradients from repeated IDs add into the same row. The example below produces gradient `[2, 2, 2]` for row 1, `[1, 1, 1]` for row 4, and zero for the other rows:

```python
import torch

embedding = torch.nn.Embedding(6, 3)
ids = torch.tensor([1, 4, 1])
embedding(ids).sum().backward()
assert torch.equal(embedding.weight.grad[1], torch.full((3,), 2.0))
```

The example was run with PyTorch 2.15.0 (CPU) on 2026-12-11; the assertion passes.

PyTorch represents this gradient densely by default; `sparse=True` is an explicit option with optimizer restrictions. Tied output weights also receive gradients through the vocabulary projection. Even a zero lookup gradient does not guarantee unchanged parameters when momentum or weight decay is active. See the [Embedding documentation](https://docs.pytorch.org/docs/2.14/generated/torch.nn.Embedding.html).

## 5. Embedding width, model width and compute

| Symbol | Meaning |
|---|---|
| $d_{emb}$ | Width of each row in the token embedding table |
| $d_{model}$ | Width of the Transformer residual stream |
| $d_{ff}$ | Intermediate width inside the feed-forward network |
| $d_{head}$ | Width of an attention head; not necessarily the embedding width |

Many Transformers use $d_{emb}=d_{model}$. Residual addition requires matching shapes at each addition, but a smaller embedding can be projected into the residual width once, before the blocks. It does not require an extra projection at every residual connection.

Direct weight tying between input and output is simplest when the widths match. Factorized designs can use additional projections to tie a smaller embedding table. With an input projection, the embedding parameter count becomes

$$
Vd_{emb}+d_{emb}d_{model}
$$

instead of $Vd_{model}$. [ALBERT](https://arxiv.org/abs/1909.11942) is an example of factorized embedding parameterization. As a hypothetical size calculation, an unfactorized table with 128,000 entries of width 12,288 has $128{,}000\times12{,}288=1{,}572{,}864{,}000$ parameters; this is not a statement about any particular model's vocabulary configuration.

Embedding gathers often depend heavily on memory bandwidth. Large matrix multiplications can be compute-bound, but small-batch autoregressive decoding can also be bandwidth-bound. Sharding and communication costs depend on the partitioning scheme, batch size and hardware; an embedding layer does not inherently require a particular collective operation or distributed sharding.
