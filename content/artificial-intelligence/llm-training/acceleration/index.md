---
title: "I.D.00 GPU acceleration"
cssclasses: [reading-index]
---

Efficient computation in a Transformer layer depends on how the GPU moves data and performs arithmetic. The FlashAttention example traces reads and writes in GPU memory. The Tensor Core example follows a matrix multiplication.

- **[[llm-flashattention-and-online-softmax_en|I.D.01 FlashAttention and Online Softmax]]** — Combine block-wise softmax summaries to compute exact attention one tile at a time.
- **[[llm-tensor-cores-and-mixed-precision_en|I.D.02 Tensor Cores and Mixed Precision]]** — Work through a Tensor Core instruction and see which precision problems FP32 accumulation addresses. Use [[computing/hpc/performance/index|II.A.00 the roofline model]] to relate throughput to memory bandwidth.
