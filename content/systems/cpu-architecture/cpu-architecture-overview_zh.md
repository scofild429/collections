---
title: "VII-I-01 CPU 架构"
unlisted: true
---

[[cpu-architecture-overview_en|VII-I-01 English]] · [[systems/cpu-architecture/index|VII-I CPU 架构]]

在一台 Intel Core i7 的 64 位 Ubuntu 上运行 `dpkg --print-architecture`，它输出 `amd64`，好像处理器是 AMD 生产的。这没有错：这个名字说的是软件按哪套 **指令集**（instruction set）构建，而不是芯片由谁生产。

这一篇解释这个结果，讲清程序和处理器之间有哪几层，以及“32 位”和“64 位”到底指什么。这个主题的其他笔记讲各个工具怎样称呼架构、CPU 扩展指令增加了什么、一个二进制程序什么时候能运行、怎样为别的 CPU 构建程序，以及 GPU 在哪里起作用。

## 1. 为什么 Intel i7 显示 amd64

在一台 Intel Core i7 的 64 位 Ubuntu 上：

```bash
dpkg --print-architecture   # amd64
uname -m                    # x86_64
lscpu                       # CPU 型号、厂商和功能
```

这是对的。`amd64` 是 Debian 和 Ubuntu 给 **软件包架构**（package architecture）起的名字，不是 CPU 厂商。x86 的 64 位扩展是 AMD 开发的，它仍然能运行以前的 x86 程序（向后兼容）。后来 Intel 也推出了一套兼容的架构，叫 **Intel 64**。

**在平常下载软件的场合，`amd64`、`x86_64` 和 `x64` 说的是同一种 64 位 x86 架构。** `arm64` 和 `aarch64` 都是 64 位 ARM 架构。各个工具怎样写这些名字，见 [[cpu-architecture-names_zh#2. 各个工具里的名字|VII-I-02 架构名称 第 2 节]]。

### 1.1 来历

| 年份 | 发生了什么 |
|---|---|
| 1978 | Intel 8086 开创 16 位的 x86 家族。 |
| 1985 | Intel 80386 带来 32 位 x86（IA-32）。 |
| 2001 | Intel Itanium 带来 IA-64，一套独立的架构。 |
| 2003 | AMD Opteron 把 AMD64 推向市场，把 x86 扩展到 64 位。 |
| 2004 | Intel 推出兼容的 64 位 x86 处理器。 |

> [!warning] IA-64 不是 AMD64
> IA-64（Itanium）既不是 AMD64，也不是 Intel 64。不要把这些名字弄混。

## 2. 程序和芯片之间的几层

从你写的程序到实际的处理器，中间隔着好几层。每一层回答一个不同的问题，只有每一层都匹配，程序才能运行：

```mermaid
flowchart TD
    A["应用程序源代码"] --> B["编译器或解释器"]
    B --> C["可执行文件和库"]
    C --> D["ABI 和操作系统接口"]
    D --> E["指令集架构（ISA）"]
    E --> F["CPU 微架构"]
    F --> G["处理器硬件"]
```

| 概念 | 意思 | 例子 |
|---|---|---|
| 处理器设计公司 | 设计 CPU 的公司 | Intel、AMD、Apple、NVIDIA |
| 处理器产品 | 你买到的处理器或产品系列 | Core i7、Ryzen、M4、Grace |
| ISA | 处理器提供给软件的指令和行为 | x86-64、AArch64、RISC-V |
| 微架构 | 某一款芯片设计在内部怎样实现 ISA | Alder Lake、Zen 4、Zen 5 |
| ISA 扩展 | ISA 之外额外的指令或能力 | AVX2、AVX-512、AMX、AES-NI |
| ABI | 编译好的程序之间要遵守的规则 | System V AMD64、Microsoft x64 |
| 操作系统 | 内核和系统软件 | Ubuntu、Rocky Linux、Windows、macOS |
| 软件平台 | 操作系统加上架构 | linux/amd64、linux/arm64 |

**指令集架构**（instruction set architecture，ISA）规定处理器运行 *哪些* 指令、这些指令怎样表现。可以把它想成芯片使用的一门语言。**微架构**（microarchitecture）规定某一款处理器 *怎样* 做到这些：它的流水线、缓存、执行单元和分支预测。两个人可以说同一门语言，但口音和语速不同；两块芯片也可以运行同一套 ISA，但微架构不同。

实现了兼容 ISA 的处理器可以运行同样的二进制程序，前提是程序需要的扩展指令（[[cpu-instruction-set-extensions_zh|VII-I-03 CPU 扩展指令]]）和软件接口（[[binary-compatibility-and-abi_zh|VII-I-04 ABI 与二进制程序]]）也都有。

## 3. 谁在做哪种指令集

从厂商的名字看不出 ISA。Intel 和 AMD 生产 x86-64 芯片；Apple、Qualcomm、NVIDIA 和华为设计的都是 ARM 芯片：

| 设计公司 | CPU 例子 | ISA |
|---|---|---|
| Intel | Core i7、Xeon | x86-64（现代型号） |
| AMD | Ryzen、EPYC | x86-64 |
| Apple | M 系列 | AArch64 |
| Qualcomm | Snapdragon X | AArch64 |
| NVIDIA | Grace | AArch64 |
| 华为 | 鲲鹏（Kunpeng） | AArch64 |
| SiFive | RISC-V 处理器 | RISC-V |

## 4. 32 位和 64 位是什么意思

**寄存器**（register）是处理器自己的草稿区，是它直接用来运算的一小块存储。**指针**（pointer）是一个存放内存地址的值。一个架构是“多少位”，说的就是这两者的宽度：

| 特性 | 典型的 32 位环境 | 典型的 64 位环境 |
|---|---|---|
| 通用寄存器宽度 | 32 位 | 64 位 |
| 指针大小 | 4 字节 | 8 字节 |
| 理论上能按字节寻址的空间 | 2^32 字节 = 4 GiB | 2^64 字节 = 16 EiB |
| x86 的例子 | IA-32 | x86-64 |
| ARM 的例子 | AArch32 | AArch64 |

实际的虚拟地址和物理地址宽度，通常比理论最大值小。有些 32 位系统可以借助 **PAE**（Physical Address Extension，物理地址扩展）使用超过 4 GiB 的物理内存；也有些 ABI 用的指针比寄存器本身窄。

64 位 CPU 不等于每条指令、每个变量都是 64 位，也不会让 CPU 比 32 位的快一倍。32 位程序能不能运行，要看硬件、内核和用户空间是否支持。在 Debian 和 Ubuntu 上，32 位软件包要通过 [[cpu-architecture-names_zh#5. Multiarch：装第二种架构的软件包|VII-I-02 Multiarch 第 5 节]] 安装。

## 5. 要记住的规则

**厂商 ≠ ISA ≠ 微架构 ≠ ABI ≠ 操作系统 ≠ 软件平台。**

选择软件时，先弄清操作系统和架构，再查 CPU 扩展指令、ABI、库，以及程序要用的加速器（GPU）。发布软件时，把三种可移植性分开看：源代码、二进制程序和容器镜像。

| 你的问题 | 去哪里看 |
|---|---|
| 这个工具用什么名字称呼我的架构？ | [[cpu-architecture-names_zh\|VII-I-02 架构名称]] |
| 为什么一个 `amd64` 程序报 `Illegal instruction`？ | [[cpu-instruction-set-extensions_zh#5. CPU 缺少某条指令时\|VII-I-03 CPU 扩展指令 第 5 节]] |
| 这个二进制程序能在这台机器上运行吗？ | [[binary-compatibility-and-abi_zh#3. 这个程序能在这里运行吗？\|VII-I-04 ABI 与二进制程序 第 3 节]] |
| 怎样为另一种 CPU 或更老的 CPU 构建程序？ | [[cross-compilation-and-cpu-targets_zh\|VII-I-05 针对 CPU 构建]] |
| 我的 GPU 代码和显卡匹配吗？ | [[gpu-architecture-and-model-portability_zh\|VII-I-06 GPU 与可移植性]] |
| 一个容器镜像怎样同时服务 Intel 和 ARM？ | [[docker-multi-platform-images_zh\|III-B-03 多架构镜像]] |
| 怎样让 Pod 不去 ARM 节点？ | [[k8s-scheduling-and-node-placement_zh#4.1 让 Pod 跑在正确的 CPU 架构上\|III-C-08 Pod 调度 第 4.1 节]] |

## 6. 我的机器

**（个人）** 我用的每台机器的原生架构或平台：

| 环境 | 原生架构 / 平台 |
|---|---|
| 运行 Ubuntu 的 Intel i7 ThinkPad | `x86_64` / `linux/amd64` |
| 运行 macOS 的 Mac mini M4 | AArch64 / `darwin/arm64` |
| M4 上的 Docker Desktop Linux 虚拟机 | `linux/arm64` |
| x86-64 宿主机上的 Proxmox 虚拟机 | 通常是 `linux/amd64`，取决于虚拟机本身 |
| Intel/AMD 服务器上的 Rocky Linux | `linux/amd64` |
| NVIDIA MX150 | Pascal GPU，计算能力 6.1（`sm_61`） |

## 7. 自测

| 问题 | 答案 |
|---|---|
| 一台运行 64 位 Ubuntu 的 Intel i7，应该用哪种 DEB 软件包架构？ | `amd64`（[[#1. 为什么 Intel i7 显示 amd64\|VII-I-01 第 1 节]]） |
| `amd64` 和 `aarch64` 有什么区别？ | `amd64` 是 64 位 x86；`aarch64` 是 64 位 ARM（[[cpu-architecture-names_zh#1. 同一种架构，好几个名字\|VII-I-02 第 1 节]]） |
| 为什么 Windows x64 可执行文件不一定能在 Linux x86-64 上原生运行？ | 可执行格式、ABI 和操作系统接口都不一样（[[binary-compatibility-and-abi_zh#2. 各平台的可执行格式和 ABI\|VII-I-04 第 2 节]]） |
| 为什么一个 amd64 程序可能报 `Illegal instruction` 而失败？ | 它可能用到了这颗 CPU 没有的扩展指令（[[cpu-instruction-set-extensions_zh#5. CPU 缺少某条指令时\|VII-I-03 第 5 节]]） |
| ARM64 的 Docker 镜像能在 Intel 的 Linux 主机上运行吗？ | 能，但要有合适的模拟或翻译支持；不能原生运行（[[docker-multi-platform-images_zh#4. 运行另一种架构的镜像\|III-B-03 第 4 节]]） |
| 用 `-march=native` 编译有什么可移植性风险？ | 它可能用上目标机器没有的 CPU 功能（[[cross-compilation-and-cpu-targets_zh#4. 用 -march 选择 CPU 级别\|VII-I-05 第 4 节]]） |
| 为什么 ONNX 模型比编译好的 C 程序更容易移植？ | ONNX 描述的是一张计算图，再由合适的、针对具体硬件的运行时去执行（[[gpu-architecture-and-model-portability_zh#3. ONNX：一个模型，多个运行时\|VII-I-06 第 3 节]]） |
| 怎样不让只支持 amd64 的 Pod 被调度到 ARM64 节点上？ | 用 `kubernetes.io/arch: amd64` 的节点选择器，或者效果相同的亲和性规则（[[k8s-scheduling-and-node-placement_zh#4.1 让 Pod 跑在正确的 CPU 架构上\|III-C-08 第 4.1 节]]） |

## 8. 参考资料

- [Debian AMD64 移植](https://www.debian.org/ports/amd64/)
- [x86-64 psABI](https://gitlab.com/x86-psABIs/x86-64-ABI)
