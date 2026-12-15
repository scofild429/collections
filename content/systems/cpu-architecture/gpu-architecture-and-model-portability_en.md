---
title: "VII-I-06 GPU Portability"
---

[[gpu-architecture-and-model-portability_zh|VII-I-06 中文版]] · [[systems/cpu-architecture/index|VII-I CPU architecture]] · [[cpu-architecture-overview_en|VII-I-01 CPU Architecture]]

In HPC and AI work, the processor is only half of the compatibility question: the graphics card (GPU) has an architecture of its own. This page shows how NVIDIA names its GPU generations, which parts of an AI program are tied to which hardware, and why an ONNX model travels further than a compiled program. Installing the NVIDIA driver is in [[ubuntu-nvidia-drivers_en|VII-C-02 NVIDIA Drivers]].

## 1. CPU and GPU are separate checks

The CPU architecture and the accelerator architecture are two independent things to check:

| Hardware | Example architecture names |
|---|---|
| Intel / AMD CPU | `x86_64`, `amd64` |
| NVIDIA Grace CPU | `aarch64`, `arm64` |
| NVIDIA Pascal GPU | for example `sm_61` |
| NVIDIA Ampere GPU | for example `sm_80`, `sm_86` |
| NVIDIA Hopper GPU | `sm_90` |
| NVIDIA Blackwell GPU | for example `sm_100`, `sm_120` |

NVIDIA gives each GPU generation a **compute capability**, a version number such as 6.1. CUDA code is compiled for it, and the matching target name is written `sm_61`.

```bash
uname -m
nvidia-smi
nvidia-smi --query-gpu=name,compute_cap --format=csv
```

The last query needs a version of `nvidia-smi` that offers that field. A GPU program has to match the host CPU architecture, the GPU compute capability, the driver, the runtime and the libraries. An amd64 CUDA image can be right for the host CPU and still hold GPU code the card can't run; the error is then `no kernel image is available for execution on the device` ([[binary-compatibility-and-abi_en#5. Common errors|VII-I-04 Common errors §5]]).

**(personal)** My NVIDIA MX150 is a Pascal GPU with compute capability 6.1 (`sm_61`); the other machines are listed in [[cpu-architecture-overview_en#6. My machines|VII-I-01 §6]].

## 2. What is tied to which hardware

| Component | How portable it is |
|---|---|
| Python or C/C++ source code | Often portable, subject to its dependencies and platform assumptions |
| Compiled native executable | Tied to an ISA, an OS and an ABI |
| Compiled Python extension | Tied to a platform and an ABI |
| ONNX model | A graph description that is generally hardware-independent |
| ONNX Runtime binary | Tied to a platform |
| CUDA runtime | Tied to the host platform |
| Compiled GPU machine code | Tied to a GPU architecture |

## 3. ONNX: one model, several runtimes

**ONNX** is a file format that stores a model as a **computation graph** (the steps of the calculation) plus its weights. ONNX Runtime then runs that graph through an **execution provider** (EP), the back end for one kind of hardware. It's like a recipe that any kitchen can cook, as long as the kitchen has the right appliances.

```mermaid
flowchart TD
    A["ONNX computation graph and weights"] --> B["ONNX Runtime CPU EP - x86-64"]
    A --> C["ONNX Runtime CPU EP - ARM64"]
    A --> D["ONNX Runtime CUDA EP"]
    B --> E["Intel / AMD CPU"]
    C --> F["ARM64 CPU"]
    D --> G["NVIDIA GPU"]
```

ONNX describes the computation, not CPU machine instructions. A suitable hardware-specific runtime runs it, which is why it's more portable than a compiled C program. How far it really travels depends on the supported operators, opset versions, data types, execution providers, custom operators and runtime dependencies.

## 4. References

- [NVIDIA CUDA GPUs and compute capability](https://developer.nvidia.com/cuda-gpus)
- [ONNX Runtime execution providers](https://onnxruntime.ai/docs/execution-providers/)
