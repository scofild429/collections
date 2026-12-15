---
title: "VII-I-06 GPU 与可移植性"
unlisted: true
---

[[gpu-architecture-and-model-portability_en|VII-I-06 English]] · [[systems/cpu-architecture/index|VII-I CPU 架构]] · [[cpu-architecture-overview_zh|VII-I-01 CPU 架构]]

在 HPC 和 AI 工作里，处理器只是兼容问题的一半：显卡（GPU）也有自己的架构。这一篇讲 NVIDIA 怎样给各代 GPU 命名、一个 AI 程序的哪些部分和哪种硬件绑在一起，以及为什么 ONNX 模型比编译好的程序更容易搬到别处。安装 NVIDIA 驱动见 [[ubuntu-nvidia-drivers_zh|VII-C-02 NVIDIA 驱动]]。

## 1. CPU 和 GPU 要分开检查

CPU 架构和加速器架构是两件要分开检查的事：

| 硬件 | 架构名称举例 |
|---|---|
| Intel / AMD CPU | `x86_64`、`amd64` |
| NVIDIA Grace CPU | `aarch64`、`arm64` |
| NVIDIA Pascal GPU | 例如 `sm_61` |
| NVIDIA Ampere GPU | 例如 `sm_80`、`sm_86` |
| NVIDIA Hopper GPU | `sm_90` |
| NVIDIA Blackwell GPU | 例如 `sm_100`、`sm_120` |

NVIDIA 给每一代 GPU 一个 **计算能力**（compute capability），是 6.1 这样的版本号。CUDA 代码就是针对它编译的，对应的目标名写作 `sm_61`。

```bash
uname -m
nvidia-smi
nvidia-smi --query-gpu=name,compute_cap --format=csv
```

最后一条查询需要提供这个字段的 `nvidia-smi` 版本。一个 GPU 程序要同时对得上宿主机的 CPU 架构、GPU 的计算能力、驱动、运行时和库。一个 amd64 的 CUDA 镜像可能对宿主机 CPU 完全合适，里面的 GPU 代码却是这块显卡跑不了的；这时的错误是 `no kernel image is available for execution on the device`（[[binary-compatibility-and-abi_zh#5. 常见错误|VII-I-04 常见错误 第 5 节]]）。

**（个人）** 我的 NVIDIA MX150 是一块 Pascal GPU，计算能力 6.1（`sm_61`）；其他机器列在 [[cpu-architecture-overview_zh#6. 我的机器|VII-I-01 第 6 节]]。

## 2. 什么跟什么硬件绑定

| 组成部分 | 可移植性 |
|---|---|
| Python 或 C/C++ 源代码 | 通常可以移植，但要看依赖和它对平台的假设 |
| 编译好的原生可执行文件 | 绑定一种 ISA、一个操作系统和一种 ABI |
| 编译好的 Python 扩展 | 绑定一个平台和一种 ABI |
| ONNX 模型 | 一份描述计算图的文件，一般和硬件无关 |
| ONNX Runtime 二进制程序 | 绑定一个平台 |
| CUDA 运行时 | 绑定宿主机平台 |
| 编译好的 GPU 机器码 | 绑定一种 GPU 架构 |

## 3. ONNX：一个模型，多个运行时

**ONNX** 是一种文件格式，把模型存成一张 **计算图**（computation graph，也就是计算的各个步骤）加上它的权重。ONNX Runtime 再通过某个 **执行提供程序**（execution provider，EP）运行这张图，EP 就是针对某一类硬件的后端。这就像一份菜谱，哪个厨房都能做，只要厨房里有合适的厨具。

```mermaid
flowchart TD
    A["ONNX 计算图和权重"] --> B["ONNX Runtime CPU EP - x86-64"]
    A --> C["ONNX Runtime CPU EP - ARM64"]
    A --> D["ONNX Runtime CUDA EP"]
    B --> E["Intel / AMD CPU"]
    C --> F["ARM64 CPU"]
    D --> G["NVIDIA GPU"]
```

ONNX 描述的是计算，不是 CPU 的机器指令。它由一个合适的、针对具体硬件的运行时来执行，所以比编译好的 C 程序更容易移植。它实际能走多远，要看支持的算子、opset 版本、数据类型、执行提供程序、自定义算子和运行时依赖。

## 4. 参考资料

- [NVIDIA CUDA GPU 与计算能力](https://developer.nvidia.com/cuda-gpus)
- [ONNX Runtime 执行提供程序](https://onnxruntime.ai/docs/execution-providers/)
