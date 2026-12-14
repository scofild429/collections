---
title: "GPU acceleration"
---

Efficient computation in a Transformer layer depends on how the GPU moves data and performs arithmetic. The FlashAttention example traces reads and writes in GPU memory. The Tensor Core example follows a matrix multiplication.

1. [[llm-flashattention-and-online-softmax_en|FlashAttention and Online Softmax]] — block-wise softmax summaries and exact attention computed in tiles.
2. [[llm-tensor-cores-and-mixed-precision_en|Tensor Cores and Mixed Precision]] — what a Tensor Core instruction computes and what FP32 accumulation fixes.

## Related

Use [[computing/hpc/performance/index|the roofline model]] to relate throughput to memory bandwidth.
