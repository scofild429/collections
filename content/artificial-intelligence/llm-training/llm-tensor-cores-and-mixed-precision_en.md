---
title: "I-B-07 Tensor Cores"
permalink: ai/llm_training/llm_tensor_cores_and_mixed_precision_en
---

[[llm-tensor-cores-and-mixed-precision_zh|I-B-07 中文版]] · [[artificial-intelligence/llm-training/index|I-B LLM training]] · [[llm-training-overview_en|I-B-01 LLM Training Overview]]

Most of the arithmetic in training a model and in running it (inference) is **matrix multiplication**: multiplying big grids of numbers. On NVIDIA GPUs this runs on special units called **Tensor Cores**, which take numbers stored with fewer bits (lower precision) to go faster.

This page explains what a Tensor Core instruction actually computes, and what adding up the results in the more precise FP32 format does and doesn't fix. How attention is cut into tiles around these multiplications is covered in [[llm-flashattention-and-online-softmax_en|I-B-06 FlashAttention and Online Softmax]].

## 1. What a Tensor Core instruction computes

A Tensor Core instruction multiplies two small matrices and adds the result to a running total (**multiply-accumulate**). Which number formats it accepts, for the inputs and for the running total, depends on the GPU generation and the instruction. Low-precision inputs with an FP32 running total are common. But it's wrong to picture every product being rounded to FP16 first and then widened to FP32. Check how precise the products and the running total really are for the instruction you use.

## 2. What FP32 accumulation does and does not fix

Keeping the running total in FP32 cuts down some rounding error, but the result still isn't exact. Several other things are separate questions: the rounding when inputs are squeezed into fewer bits (quantization), conversions of the output, the optimizer's own stored numbers, the full-precision master copy of the weights, and loss scaling (multiplying the loss so small gradients don't vanish).

See the [NVIDIA PTX matrix instruction documentation](https://docs.nvidia.com/cuda/parallel-thread-execution/#warp-level-matrix-instructions-mma).
