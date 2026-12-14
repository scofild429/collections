---
title: "II.A.03 峰值 FLOP/s 与 Roofline 模型"
unlisted: true
permalink: notes/hpc/hpc_peak_flops_and_roofline_zh
---

[[hpc-peak-flops-and-roofline_en|II.A.03 English]] · [[computing/hpc/performance/index|II.A.00 计算性能]] · [[hpc-overview_zh|II.A.01 HPC 总览]]

本篇从向量宽度、FMA 单元和时钟频率推算 CPU 每秒能发出多少次浮点运算，并说明为什么大多数程序远远达不到这个数字。数字格式本身见 [[hpc-floating-point-precision_zh|II.A.02 浮点精度]]；Roofline 中内存一侧的细节见 [[hpc-numa-and-cache-coherence_zh|II.B.02 NUMA 与缓存一致性]]。

## 1. SIMD 与向量宽度

**SIMD**（*Single Instruction, Multiple Data*，单指令多数据）指一条指令对打包在宽向量寄存器中的多个数据元素执行同一操作。

| 指令集 | 寄存器宽度 | FP64 通道 | FP32 通道 | FP16/BF16 通道 |
|---|---:|---:|---:|---:|
| x86 SSE、Arm NEON | 128 位 | 2 | 4 | 8 |
| x86 AVX / AVX2 | 256 位 | 4 | 8 | 16 |
| x86 AVX-512 | 512 位 | 8 | 16 | 32 |
| Arm SVE / SVE2 | 128–2048 位（因芯片而异） | 宽度 ÷ 64 | 宽度 ÷ 32 | 宽度 ÷ 16 |

通道数 = 寄存器宽度 ÷ 元素大小。精度减半，通道数加倍。

指令集中的向量宽度不等于硬件宽度：

- AMD Zen 4 支持 AVX-512，但大多数 512 位操作在 256 位数据通路上分两半执行。
- Intel 自第 12 代（Alder Lake）起的消费级 CPU 完全不提供 AVX-512。

务必核对具体的微架构。参见 [Intel AVX-512 概述](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-avx-512-instructions.html)。

## 2. FLOP、FMA、延迟与吞吐量

| 术语 | 含义 |
|---|---|
| **FLOP** | 一次浮点运算；**FLOP/s** 是速率。 |
| **FMA** | 融合乘加：计算 `a * b + c`，只舍入一次。按惯例，每个元素计为 **2 FLOP**。 |
| **延迟** | 结果可被使用之前需要的周期数。 |
| **吞吐量** | 每个周期能开始多少条相互独立的指令。 |

两者差别很大。在许多较新的 x86 核心上，一条 FMA 的延迟约为 4 个周期，而两个 FMA 单元每个周期都能各自开始一条新的 FMA。只有一个累加器的循环（`sum += a[i] * b[i]`）每次都要等上一次的结果，只能达到峰值的一小部分。

要让两个单元都忙起来，大约需要 延迟 × 吞吐量 = 4 × 2 = **8 个相互独立的累加器**。在允许重结合时编译器会自动这样做，例如 `-ffast-math` 或 OpenMP `reduction`（这会改变舍入，见 [[hpc-floating-point-precision_zh#2. 低精度的失效方式|II.A.02 顺序依赖]]）。具体处理器的数据请查 [Intel 优化参考手册](https://cdrdv2-public.intel.com/814199/356477-Optimization-Reference-Manual-V2-002.pdf) 或类似的厂商资料。

## 3. 理论峰值 FLOP/s

$$
P_\text{peak} = N_\text{cores} \times f \times \underbrace{\frac{W}{b} \times 2 \times N_\text{FMA}}_{\text{每核每周期的 FLOP}}
$$

其中 $f$ 是持续时钟频率，$W$ 是向量宽度（位），$b$ 是元素大小（位），2 是每次 FMA 的 FLOP 数，$N_\text{FMA}$ 是一个核心每周期能开始的全宽 FMA 指令数。

**计算实例。** 假设：

| 参数 | 取值 |
|---|---|
| 向量 | FP32 上的 512 位向量：$W/b = 512/32 = 16$ 个元素/指令 |
| FMA 单元 | 每核每周期 2 条全宽 FMA 指令 |
| 核心与频率 | 32 个物理核心，在这种向量负载下维持 3.0 GHz |

$$
P = 32 \times 3.0\times10^9 \times 16 \times 2 \times 2 = 6.144\times10^{12}\ \text{FLOP/s}
$$

即 **FP32 下 6.144 TFLOP/s**，或 **FP64 下 3.072 TFLOP/s**（8 个通道而不是 16 个）。

注意事项：

- 这是算术上限，绝不是实测的应用速度。
- 重度向量负载下的时钟频率往往低于标称的基础/加速频率。
- 只数**物理核心**。SMT/超线程的兄弟线程共享同一组 FMA 单元，不增加峰值 FLOP/s（见 [[hpc-node-hardware-hierarchy_zh#3. SMT 与内存控制器|II.B.01 层次 §3]]）。

## 4. Roofline：程序能达到峰值吗？

大多数程序受限于**内存带宽**，而不是算术运算。Roofline 模型把这一点明确表达出来：

$$
P_\text{attainable} = \min\left(P_\text{peak},\ I \times B_\text{mem}\right),
\qquad I = \frac{\text{FLOPs}}{\text{与内存之间传输的字节数}}
$$

$I$ 是计算核（kernel）的**算术强度**，$B_\text{mem}$ 是内存带宽。

```mermaid
flowchart TD
  K["计算核：统计 FLOP 数和传输的字节数"] --> I["算术强度 I = FLOP / 字节"]
  I --> Q{"I 是否不低于机器平衡点<br/>P_peak / B_mem ？"}
  Q -->|是| CB["计算受限<br/>上限 = P_peak"]
  Q -->|否| MB["内存受限<br/>上限 = I × B_mem"]
  MB --> F["少搬字节：<br/>缓存分块、数据布局、更低精度"]
  CB --> G["高效发出 FLOP：<br/>向量化、FMA、足够的累加器"]
```

接着第 3 节的例子，用 FP64（3.072 TFLOP/s）和 8 通道 DDR4-3200：$B_\text{mem} = 8 \times 25.6 = 204.8$ GB/s。

| 计算核 | 强度 | 可达性能 |
|---|---|---|
| **机器平衡点** = 3072 / 204.8 | ≈ **15 FLOP/字节** | 计算核的强度至少要达到这个值才是计算受限。 |
| **STREAM triad** `a[i] = b[i] + s * c[i]`：每 24 字节 2 FLOP（读 `b`、`c`，写 `a`） | $I ≈ 0.083$ | 最多 ≈ **17 GFLOP/s**，约为峰值的 0.6 % |
| **稠密矩阵乘**（分块 DGEMM） | 高：从缓存中重用数据 | 可以接近峰值 |

所以第一个优化问题通常是“怎样少搬一些字节？”（缓存分块、数据布局、更低精度），而不是“怎样发出更多 FLOP？”。
