---
title: "II-A-03 FLOP/s 与 Roofline"
unlisted: true
permalink: notes/hpc/hpc_peak_flops_and_roofline_zh
---

[[hpc-peak-flops-and-roofline_en|II-A-03 English]] · [[computing/hpc/index|II-A HPC]] · [[hpc-overview_zh|II-A-01 HPC 总览]]

处理器厂商会宣传一个最高速度：芯片每秒能对小数做多少次运算（浮点运算，**FLOP**）。这一篇讲这个数字是怎么从芯片的设计算出来的，以及为什么大多数真实的程序连边都摸不到。数字格式本身见 [[hpc-floating-point-precision_zh|II-A-02 浮点精度]]。内存那一侧的情况见 [[hpc-numa-and-cache-coherence_zh|II-A-05 NUMA 与缓存一致性]]。

## 1. SIMD 与向量宽度

**SIMD**（*Single Instruction, Multiple Data*，单指令多数据）是说一条指令同时对好几个数做同一个运算。这些数并排放在处理器里一个很宽的存储格里，叫 **向量寄存器**（vector register），其中每个位置叫一个 **通道**（lane）。可以想象一个收银员一次就扫完整篮商品，而不是一件一件地扫。

| 指令集 | 寄存器宽度 | FP64 通道 | FP32 通道 | FP16/BF16 通道 |
|---|---:|---:|---:|---:|
| x86 SSE、Arm NEON | 128 位 | 2 | 4 | 8 |
| x86 AVX / AVX2 | 256 位 | 4 | 8 | 16 |
| x86 AVX-512 | 512 位 | 8 | 16 | 32 |
| Arm SVE / SVE2 | 128–2048 位（因芯片而异） | 宽度 ÷ 64 | 宽度 ÷ 32 | 宽度 ÷ 16 |

通道数 = 寄存器宽度 ÷ 一个数的大小。精度减半，通道数就翻倍。

指令集承诺的宽度，不一定是硬件真正有的宽度：

- AMD Zen 4 能看懂 AVX-512，但大多数 512 位运算是拆成两个 256 位的一半来做的。
- Intel 从第 12 代（Alder Lake）起的消费级处理器，根本不提供 AVX-512。

一定要查清楚具体的处理器设计。你自己的 CPU 报告了哪些扩展指令、x86-64 怎样把它们分成几个级别，见 [[cpu-instruction-set-extensions_zh#4. 看看你的 CPU 支持什么|VII-I-03 CPU 扩展指令 第 4 节]]。另见 [Intel AVX-512 概述](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-avx-512-instructions.html)。

## 2. FLOP、FMA、延迟与吞吐量

| 术语 | 含义 |
|---|---|
| **FLOP** | 一次浮点运算。**FLOP/s** 是每秒做多少次。 |
| **FMA** | 融合乘加：一步算出 `a * b + c`，只舍入一次。按惯例，**每个数计为 2 FLOP**。 |
| **延迟** | 要过多少个时钟节拍（周期），结果才能拿来用。 |
| **吞吐量** | 每个周期能开始多少条互不依赖的指令。 |

这两个差别很大。在许多较新的 x86 核心上，一条 FMA 要大约 4 个周期才算完，但两个 FMA 单元每个周期都能各自开始一条新的。这就像洗衣机：洗一桶要花一阵子，但有两台的话，哪台一空出来，你就能马上再放一桶进去。一个把所有东西加进同一个总和的循环（`sum += a[i] * b[i]`）每次都得等上一次的结果，所以只能达到最高速度的一小部分。

要让两个单元都忙起来，大约需要 延迟 × 吞吐量 = 4 × 2 = **8 个各自独立的累加总和**。如果允许编译器改变求和的顺序，它会替你这么做，比如用 `-ffast-math` 或 OpenMP `reduction`。这会让舍入有一点点不同（见 [[hpc-floating-point-precision_zh#2. 低精度的失效方式|II-A-02 顺序依赖]]）。某个具体处理器的数字，可以查 [Intel 优化参考手册](https://cdrdv2-public.intel.com/814199/356477-Optimization-Reference-Manual-V2-002.pdf) 里的表格，或者厂商自己的资料。

## 3. 理论峰值 FLOP/s

最高速度 = 核心数 × 时钟频率 × 每个核心每个节拍能做的 FLOP 数：

$$
P_\text{peak} = N_\text{cores} \times f \times \underbrace{\frac{W}{b} \times 2 \times N_\text{FMA}}_{\text{每核每周期的 FLOP}}
$$

其中 $f$ 是芯片能一直保持的时钟频率，$W$ 是向量宽度（位），$b$ 是一个数的大小（位），2 是每次 FMA 的 FLOP 数，$N_\text{FMA}$ 是一个核心每个周期能开始的全宽 FMA 指令数。

**算一个例子。** 假设一个处理器有：

| 参数 | 取值 |
|---|---|
| 向量 | FP32 上的 512 位向量：$W/b = 512/32 = 16$ 个元素/指令 |
| FMA 单元 | 每核每周期 2 条全宽 FMA 指令 |
| 核心与频率 | 32 个物理核心，在这种向量负载下维持 3.0 GHz |

$$
P = 32 \times 3.0\times10^9 \times 16 \times 2 \times 2 = 6.144\times10^{12}\ \text{FLOP/s}
$$

即 **FP32 下 6.144 TFLOP/s**，或 **FP64 下 3.072 TFLOP/s**（8 个通道而不是 16 个）。

要记住：

- 这是算出来的上限，不是任何真实程序测出来的速度。
- 在大量向量运算下，芯片的实际频率往往比宣传的基础频率或加速频率低。
- 只数 **物理核心**。SMT（超线程）的线程共用同一组 FMA 单元，所以对最高速度没有任何增加（见 [[hpc-node-hardware-hierarchy_zh#3. SMT 与内存控制器|II-A-04 层次 §3]]）。

## 4. Roofline：程序能达到峰值吗？

大多数程序慢，是被 **内存带宽**（数据从内存送进来的速度）拖住了，而不是因为芯片算得不够快。厨师做菜的速度，取决于食材从仓库送过来的速度。**Roofline 模型**（屋顶线模型）把这一点写成了公式：

$$
P_\text{attainable} = \min\left(P_\text{peak},\ I \times B_\text{mem}\right),
\qquad I = \frac{\text{FLOPs}}{\text{与内存之间传输的字节数}}
$$

$I$ 是你正在看的那段代码（它的“计算核”，kernel）的 **算术强度**（arithmetic intensity）：每搬动一个字节，它做多少次运算。$B_\text{mem}$ 是内存带宽。每个字节只做很少运算的代码是 **内存受限**（memory-bound）的：它在等数据。每个字节做很多运算的代码是 **计算受限**（compute-bound）的：它受芯片最高速度的限制。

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
| **机器平衡点** = 3072 / 204.8 | ≈ **15 FLOP/字节** | 代码每个字节至少要做这么多运算，才算计算受限。 |
| **STREAM triad** `a[i] = b[i] + s * c[i]`：每 24 字节 2 FLOP（读 `b`、`c`，写 `a`） | $I ≈ 0.083$ | 最多 ≈ **17 GFLOP/s**，约为最高速度的 0.6 % |
| **稠密矩阵乘**（分块 DGEMM） | 高：它重复使用已经在缓存里的数据 | 可以接近最高速度 |

所以想让程序变快，第一个问题通常是“怎样少搬一些字节？”（趁数据还在缓存里多用几次、把数据排得更好、每个数少用一些位），很少是“怎样算得更快？”。
