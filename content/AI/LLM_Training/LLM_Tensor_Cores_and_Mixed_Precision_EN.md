---
title: "Tensor Cores and Mixed Precision"
---

# Tensor Cores and Mixed Precision

中文版：[[LLM_Tensor_Cores_and_Mixed_Precision_ZH]] · Overview: [[LLM_Training_Overview_EN|LLM Training Overview]]

Most of the arithmetic in training and inference is matrix multiplication, and on NVIDIA GPUs it runs on Tensor Cores with low-precision inputs. This note covers what a Tensor Core instruction computes and what accumulating in FP32 does and does not fix. How attention is tiled around these products is covered in [[LLM_FlashAttention_and_Online_Softmax_EN|FlashAttention and Online Softmax]].

## 1. What a Tensor Core instruction computes

Tensor Core instructions perform matrix multiply-accumulate operations. The supported input and accumulation types depend on the GPU architecture and on the instruction. Low-precision inputs with FP32 accumulation are common, but it is misleading to describe every multiplication as first rounded to FP16 and then expanded to FP32. Check the product precision and the accumulation behavior of the instruction you select.

## 2. What FP32 accumulation does and does not fix

FP32 accumulation reduces some rounding error; it does not make the computation exact. Input quantization, output casts, optimizer state, master weights and loss scaling are separate considerations.

See the [NVIDIA PTX matrix instruction documentation](https://docs.nvidia.com/cuda/parallel-thread-execution/#warp-level-matrix-instructions-mma).
