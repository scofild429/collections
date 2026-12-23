---
title: "I-B-02 Tokens and Embeddings"
permalink: ai/llm_training/llm_tokenizers_and_embeddings_en
---

[[llm-tokenizers-and-embeddings_zh|I-B-02 中文版]] · [[artificial-intelligence/llm-training/index|I-B LLM training]] · [[llm-training-overview_en|I-B-01 LLM Training Overview]]

A language model never actually sees text. First a **tokenizer** chops the text into pieces (tokens) and replaces each piece with an ID number from its list of known pieces, the **vocabulary**. Then an **embedding table** swaps each ID for a list of numbers (a **vector**) that the model can calculate with.

This page covers how a BPE tokenizer is trained, what changes with a bigger or smaller vocabulary, the shapes of the data on the way from text to model, when the embedding table itself is trained, and how its width relates to the rest of the model and to the cost of computing. Where each token sits in the text is added separately; see [[llm-position-encoding-rope-and-yarn_en|I-B-03 Position Encoding: RoPE and YaRN]].

```mermaid
flowchart LR
    T["Text"] --> K["Tokenizer"]
    K -->|"IDs [B, N]"| E["Embedding table E: V × d_emb"]
    E -->|"vectors [B, N, d_emb]"| M["Transformer blocks"]
```

## 1. Training a BPE tokenizer

**Byte Pair Encoding (BPE)** builds a vocabulary from a large sample of text (the training corpus). It starts with single units and keeps merging the pair that appears side by side most often into a new, longer unit. For example, "t" and "h" become "th", and later "th" and "e" become "the". What it starts from depends on the version: single characters for character-based BPE, or the 256 possible byte values for byte-level BPE. Other choices also shape the result: how the text is cleaned up first (normalization), where it's split before merging (pre-tokenization), special tokens and when to stop merging.

A tokenizer is usually trained, or picked, before the language model is trained, and then never changed. You can add to the vocabulary later, but then the model's input embeddings and its output layer for the vocabulary have to be updated too. BPE is one kind of tokenizer; WordPiece and Unigram are others. See the [Tokenizers component documentation](https://huggingface.co/docs/tokenizers/en/components).

## 2. Vocabulary size trade-offs

| Choice | Typical trade-off |
|---|---|
| Smaller vocabulary | Smaller tables at the input and output, but the same text usually needs more tokens |
| Larger vocabulary | Usually fewer tokens for the same text, but bigger tables and more scores (logits) to compute at each position |
| Different training corpus | Different words get their own tokens and text is split differently, even with the same vocabulary size |

A bigger vocabulary doesn't guarantee that the model answers faster. The number of tokens, the cost of the output layer, the hardware and the mix of languages all play a part. Working at the byte level means any text can be turned into tokens, with no "unknown" pieces, but the token IDs don't have to match the raw byte values. The cleanup step may change the text, so whether you get exactly the original text back after turning it into tokens and back again is something to test for each tokenizer, not something you can assume.

## 3. From text to model input

Models handle several texts at once in a **batch**. Data is stored in **tensors**, grids of numbers with several dimensions, and their **shape** lists the size of each dimension. With vocabulary size $V$, batch size $B$, text length $N$ (in tokens) and embedding width $d_{emb}$:

1. The tokenizer turns text into ID numbers, shaped `[N]`, or `[B, N]` for a batch.
2. The embedding table $E\in\mathbb R^{V\times d_{emb}}$ has one row per vocabulary entry. For each ID, the model looks up that row.
3. The result has the shape `[N, d_emb]`, or `[B, N, d_emb]` for a batch.

Tokenizing usually runs on the main processor (CPU) and the model on a GPU or similar chip, but that's a design choice, not a rule. A token that appears twice uses the same row twice. An ID names an entry in the vocabulary, not one particular appearance in the text.

These rows, one per token, aren't the sentence embeddings used for search, where one vector describes a whole text. For those, see [[embeddings-and-semantic-similarity_en|I-D-01 Semantic Similarity]].

Inside the model, the same calculation (a linear transformation) is applied to each position separately:

$$
[N,d_{model}][d_{model},d_{out}]=[N,d_{out}].
$$

Because every position gets the same calculation, the model can handle texts of different lengths. That doesn't mean it can handle texts of any length. How positions are encoded, what lengths it saw during training, the cost of attention, the memory needed for its cache of past tokens (the KV cache) and limits in the software all cap the usable length.

## 4. When embeddings are trainable

| Training phase | Possible embedding treatment |
|---|---|
| Pretraining | Usually trained together with the rest of the model |
| Continued pretraining | Usually still trained; adding to the vocabulary is optional |
| Supervised fine-tuning (SFT) | Trained when the whole model is fine-tuned; often **frozen** (left unchanged) when only small add-on layers (adapters) are trained |
| RLHF or DPO | Trained or frozen, depending on the recipe |

Freezing the embeddings doesn't, on its own, stop the model from gaming its reward (reward hacking) or forgetting what it learned. Those also depend on the training goal, the data, the training method and the rest of the model.

During training, each number in the model is nudged by its **gradient**, which says which way and how much to change it. For a plain embedding lookup, the gradients from a repeated ID add up in the same row. The example below gives row 1 the gradient `[2, 2, 2]` (ID 1 appears twice), row 4 the gradient `[1, 1, 1]`, and zero to every other row:

```python
import torch

embedding = torch.nn.Embedding(6, 3)
ids = torch.tensor([1, 4, 1])
embedding(ids).sum().backward()
assert torch.equal(embedding.weight.grad[1], torch.full((3,), 2.0))
```

I ran the example with PyTorch 2.15.0 (CPU) on 2026-12-11, and the check passes.

By default, PyTorch stores this gradient in full, zeros included. `sparse=True` stores only the non-zero rows, but not every optimizer supports that. If the output layer shares its weights with the embedding table ("tied" weights), the table also gets gradients from the output side. And even a row with zero gradient can still change, if the optimizer uses momentum or weight decay. See the [Embedding documentation](https://docs.pytorch.org/docs/2.14/generated/torch.nn.Embedding.html).

## 5. Embedding width, model width and compute

| Symbol | Meaning |
|---|---|
| $d_{emb}$ | Width of each row in the token embedding table |
| $d_{model}$ | Width of the **residual stream**, the main vector that is passed from block to block and added to at each step |
| $d_{ff}$ | Width of the middle layer inside the feed-forward network |
| $d_{head}$ | Width of one attention head; not necessarily the same as the embedding width |

Many Transformers use $d_{emb}=d_{model}$. Each addition in the residual stream needs both sides to have the same shape. But a narrower embedding can be widened to the residual width once, before the first block (a **projection**). It doesn't need a projection at every addition.

Sharing ("tying") the input and output weights directly is easiest when the widths match. Factorized designs add extra projections so a smaller embedding table can still be tied. With an input projection, the number of embedding parameters (trainable numbers) becomes

$$
Vd_{emb}+d_{emb}d_{model}
$$

instead of $Vd_{model}$. [ALBERT](https://arxiv.org/abs/1909.11942) is an example of this factorized design. To get a feel for the size, here's a made-up example: a plain table with 128,000 entries of width 12,288 has $128{,}000\times12{,}288=1{,}572{,}864{,}000$ parameters. That's only arithmetic, not a claim about any real model's vocabulary.

Looking up embedding rows mostly waits on memory speed (bandwidth). Big matrix multiplications are often limited by calculating speed instead. But writing text one token at a time with a small batch can also end up waiting on memory. When a model is split across several GPUs (sharding), the cost of passing data between them depends on how it's split, the batch size and the hardware. An embedding layer doesn't by nature need any particular way of splitting or communicating.
