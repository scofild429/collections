---
title: "I-B-07 Tensor Core"
unlisted: true
permalink: ai/llm_training/llm_tensor_cores_and_mixed_precision_zh
---

[[llm-tensor-cores-and-mixed-precision_en|I-B-07 English]] · [[artificial-intelligence/llm-training/index|I-B LLM 训练]] · [[llm-training-overview_zh|I-B-01 LLM 训练总览]]

训练一个模型和运行它（推理）时，大部分计算都是 **矩阵乘法**：把很大的数字表格相乘。在 NVIDIA GPU 上，这些乘法跑在一种叫 **Tensor Core** 的专用单元上，它用位数更少（精度更低）的数来换取更快的速度。

这一篇讲一条 Tensor Core 指令到底算了什么，以及用更精确的 FP32 格式把结果加起来，能解决什么、不能解决什么。注意力是怎么围绕这些乘法切成小块的，见 [[llm-flashattention-and-online-softmax_zh|I-B-06 FlashAttention 与在线 softmax]]。

## 1. Tensor Core 指令计算什么

一条 Tensor Core 指令把两个小矩阵相乘，再把结果加到一个累计总和上（**乘加**，multiply-accumulate）。它接受哪些数字格式（包括输入和累计总和），取决于 GPU 是哪一代、用的是哪条指令。低精度输入加 FP32 累计总和很常见。但如果你以为每个乘积都是先舍入到 FP16、再扩展成 FP32，那就错了。对你用的那条指令，要查清楚乘积和累计总和到底有多精确。

## 2. FP32 累加能解决什么、不能解决什么

用 FP32 保存累计总和，能减少一部分舍入误差，但结果仍然不是精确的。还有几件事是另外的问题：输入被压缩成更少位数时的舍入（量化）、输出的格式转换、优化器自己存的数字、权重的全精度主副本（master weights），以及损失缩放（loss scaling，把损失乘大一些，免得很小的梯度消失掉）。

参见 [NVIDIA PTX 矩阵指令文档](https://docs.nvidia.com/cuda/parallel-thread-execution/#warp-level-matrix-instructions-mma)。
