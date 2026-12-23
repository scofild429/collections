---
title: "VII-I-03 CPU 扩展指令"
unlisted: true
---

[[cpu-instruction-set-extensions_en|VII-I-03 English]] · [[systems/cpu-architecture/index|VII-I CPU 架构]] · [[cpu-architecture-overview_zh|VII-I-01 CPU 架构]]

两颗处理器可以都是 x86-64，却不一定支持同样的指令。新的芯片会加上 **指令集扩展**（instruction set extensions）：为向量运算、加密这类工作额外准备的指令。一个程序如果构建时用了这些指令，到了没有它们的芯片上就会崩溃，哪怕它的软件包写着 `amd64`。

这一篇列出常见的扩展、把它们分组的 x86-64 功能级别、怎样查看你的 CPU 有哪些，以及 `Illegal instruction` 是什么意思。怎样按某个级别构建程序，见 [[cross-compilation-and-cpu-targets_zh#4. 用 -march 选择 CPU 级别|VII-I-05 针对 CPU 构建 第 4 节]]。

## 1. 常见的扩展

| 扩展 | 用途 |
|---|---|
| SSE / SSE2 / SSE4 | SIMD 浮点和整数运算 |
| AVX / AVX2 | 更宽的向量运算 |
| AVX-512 | 512 位向量运算和相关能力 |
| FMA | 融合乘加（fused multiply-add） |
| AES-NI | 更快的 AES 加密 |
| AMX | 按块（tile）做矩阵运算，用于 AI 等工作 |

## 2. SIMD：一条指令，很多个数

**SIMD**（Single Instruction, Multiple Data，单指令多数据）让一条向量指令同时处理多个数，就像收银员一次扫完整篮商品。做 FP32 加法时，128 位向量能放 4 个数，256 位能放 8 个，512 位能放 16 个。实际速度要看处理器和具体工作。完整的表格，包括其他数字格式和各厂商的例外，见 [[hpc-peak-flops-and-roofline_zh#1. SIMD 与向量宽度|II-A-03 FLOP/s 与 Roofline 第 1 节]]。

## 3. x86-64 功能级别

把每个扩展都列出来太长，所以 x86-64 把它们分成几个 **功能级别**（feature levels）。这样一个程序、甚至整个操作系统，就可以说“我至少需要 v3 级别”。

| 级别 | 要求的部分功能（不是完整列表） |
|---|---|
| x86-64 基线（v1） | SSE2 和 x86-64 的基本功能 |
| x86-64-v2 | SSE3、SSSE3、SSE4.1、SSE4.2、POPCNT |
| x86-64-v3 | AVX、AVX2、FMA、BMI1、BMI2 |
| x86-64-v4 | 规定的几组 AVX-512 子集 |

高级别包含低级别的全部要求。这些级别没有涵盖所有可能的扩展，也不保证任何速度。

比如 Rocky Linux 10 至少需要 x86-64-v3 的 CPU，所以给它用的虚拟机必须提供这个级别（[[freeipa-overview-and-planning_zh#2. Rocky Linux 10 提供的版本|VI-E-01 FreeIPA 总览与规划 第 2 节]]）。

## 4. 看看你的 CPU 支持什么

```bash
lscpu | grep Flags

grep -m1 '^flags' /proc/cpuinfo | tr ' ' '\n' | \
  grep -E '^(sse.*|avx.*|fma|aes|amx.*)$'

# 在较新的、用 glibc 的 x86-64 系统上，查看 glibc-hwcaps：
/lib64/ld-linux-x86-64.so.2 --help
```

前两条命令列出 CPU 的 **标志**（flags），每个扩展对应一个短名字。第二条只保留向量、FMA、AES 和 AMX 相关的标志。最后一条询问动态加载器（每个程序都由它启动）：在这台机器上它能使用哪些 glibc-hwcaps 级别。

## 5. CPU 缺少某条指令时

程序如果用到一条你的 CPU 不支持的指令，可能会这样终止：

```text
Illegal instruction (core dumped)
```

哪怕它的软件包标着 `amd64`，也可能出现这种情况，因为这个标签说的是 ISA，不是扩展指令。把 CPU 的标志（第 4 节）和程序构建时的设置对比一下。出现这种情况的一种原因，是程序按比你的 CPU 更新的级别构建（[[cross-compilation-and-cpu-targets_zh#4. 用 -march 选择 CPU 级别|VII-I-05 第 4 节]]）。原因看起来相近的其他错误见 [[binary-compatibility-and-abi_zh#5. 常见错误|VII-I-04 ABI 与二进制程序 第 5 节]]。在 Kubernetes 里，需要 AVX2 之类功能的工作负载，可能要额外的节点标签和亲和性规则（[[k8s-scheduling-and-node-placement_zh#4.1 让 Pod 跑在正确的 CPU 架构上|III-C-08 Pod 调度 第 4.1 节]]）。

## 6. 参考资料

- [x86-64 psABI](https://gitlab.com/x86-psABIs/x86-64-ABI)，功能级别就是在这里定义的
- [GCC x86 选项](https://gcc.gnu.org/onlinedocs/gcc/x86-Options.html)
