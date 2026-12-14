---
title: "I.C.00 Model architecture"
cssclasses: [reading-index]
---

Start with the path from text to predictions. Follow the token IDs into the embedding table, then see how the model represents position, routes work to experts and predicts future tokens.

- **[[llm-training-overview_en|I.C.01 LLM Training Overview]]** — Trace one token through the model and compare the objectives used in post-training.
- **[[llm-tokenizers-and-embeddings_en|I.C.02 LLM Tokenizers and Token Embeddings]]** — Train a BPE tokenizer and follow token IDs into trainable embeddings. Relate vocabulary size and embedding width to tensor shapes.
- **[[llm-position-encoding-rope-and-yarn_en|I.C.03 Position Encoding: RoPE and YaRN]]** — Compare ways to represent position, implement RoPE and see how YaRN extends the context.
- **[[llm-mixture-of-experts_en|I.C.04 Mixture of Experts]]** — Trace how a router selects experts, where shared experts fit and how two balancing methods distribute the load.
- **[[llm-multi-token-prediction_en|I.C.05 Multi-Token Prediction]]** — Compare MTP with speculative decoding. The proposal to combine MTP with a value head remains unvalidated. Continue with [[artificial-intelligence/llm-training/acceleration/index|I.D.00 GPU acceleration]] to see how attention and matrix products run on the hardware.
