---
title: "I.D.02 Tensor Core 与混合精度"
unlisted: true
permalink: ai/llm_training/llm_tensor_cores_and_mixed_precision_zh
---

[[llm-tensor-cores-and-mixed-precision_en|I.D.02 English]] · [[artificial-intelligence/llm-training/acceleration/index|I.D.00 GPU 加速]] · [[llm-training-overview_zh|I.C.01 LLM 训练总览]]

训练和推理中的大部分运算是矩阵乘法；在 NVIDIA GPU 上，它们以低精度输入在 Tensor Core 上执行。本篇说明 Tensor Core 指令计算的是什么，以及用 FP32 累加能解决什么、不能解决什么。注意力如何围绕这些矩阵乘法分块，见 [[llm-flashattention-and-online-softmax_zh|I.D.01 FlashAttention 与在线 softmax]]。

## 1. Tensor Core 指令计算什么

Tensor Core 指令执行矩阵乘加（multiply-accumulate）运算。支持哪些输入类型和累加类型，取决于 GPU 架构和具体指令。低精度输入加 FP32 累加很常见，但把每一次乘法都说成“先舍入到 FP16 再扩展为 FP32”是误导性的。要针对所选指令核实乘积的精度和累加行为。

## 2. FP32 累加能解决什么、不能解决什么

FP32 累加能减少一部分舍入误差，但不能使计算变得精确。输入量化、输出类型转换、优化器状态、主权重（master weights）和损失缩放（loss scaling）是需要另外考虑的问题。

参见 [NVIDIA PTX 矩阵指令文档](https://docs.nvidia.com/cuda/parallel-thread-execution/#warp-level-matrix-instructions-mma)。
