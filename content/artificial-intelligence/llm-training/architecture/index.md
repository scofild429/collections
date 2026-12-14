---
title: "Model architecture"
---

Start with the path from text to predictions. Follow the token IDs into the embedding table, then see how the model represents position, routes work to experts and predicts future tokens.

1. [[llm-training-overview_en|LLM Training Overview]] — one token through the model, plus a comparison of the post-training objectives.
2. [[llm-tokenizers-and-embeddings_en|LLM Tokenizers and Token Embeddings]] — BPE training, vocabulary size, tensor shapes, trainable embeddings and embedding width.
3. [[llm-position-encoding-rope-and-yarn_en|Position Encoding: RoPE and YaRN]] — why position is needed, the common methods, RoPE with code, and YaRN context extension.
4. [[llm-mixture-of-experts_en|Mixture of Experts]] — routing, shared experts, and two ways to balance the load.
5. [[llm-multi-token-prediction_en|Multi-Token Prediction]] — MTP versus speculative decoding, and an unvalidated proposal that combines MTP with a value head.

## Related

Continue with [[artificial-intelligence/llm-training/acceleration/index|GPU acceleration]] to see how attention and matrix products run on the hardware.
