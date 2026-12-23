---
title: "VII-I-04 ABI 与二进制程序"
unlisted: true
---

[[binary-compatibility-and-abi_en|VII-I-04 English]] · [[systems/cpu-architecture/index|VII-I CPU 架构]] · [[cpu-architecture-overview_zh|VII-I-01 CPU 架构]]

一个程序即使和处理器匹配，也可能运行不起来。Windows x64 的 `.exe` 在 Linux x86-64 上启动不了；一个 Ubuntu 的二进制程序，在 CPU 相同但版本较老的 Rocky Linux 上也可能失败。

这一篇讲编译好的程序除了指令集还依赖哪几层，给出“这个程序能在这里运行吗？”的检查清单，比较运行“为其他环境构建的程序”的几种办法，并列出常见的错误信息和最先该查的地方。清单的第一项是 CPU 扩展指令，见 [[cpu-instruction-set-extensions_zh|VII-I-03 CPU 扩展指令]]。

## 1. ABI 是什么

光是 ISA 匹配还不够。**ABI**（application binary interface，应用二进制接口）规定编译好的代码在二进制层面要遵守的规则：**调用约定**（calling convention，函数怎样接收参数、怎样返回结果）、数据布局、对齐、寄存器的用法，以及栈的规则。如果说 ISA 是芯片使用的语言，ABI 就是大家共用的表格格式：哪个格子放哪个值。这样，分开构建的程序才能互相传递数据。

## 2. 各平台的可执行格式和 ABI

每个操作系统还要求程序用它自己的文件格式，叫 **可执行格式**（executable format），就像邮局只收它规定尺寸的信封：

| 平台 | ISA | 可执行格式 | 典型 ABI |
|---|---|---|---|
| Ubuntu / Rocky Linux x86-64 | x86-64 | ELF | System V AMD64 |
| Linux ARM64 | AArch64 | ELF | AArch64 Linux |
| Windows x64 | x86-64 | PE | Microsoft x64 |
| Intel macOS | x86-64 | Mach-O | Darwin x86-64 |
| Apple Silicon macOS | AArch64 | Mach-O | Darwin ARM64 |

所以 Windows x64 和 Linux x86-64 的 ISA 一样，但可执行格式、ABI 和操作系统接口都不一样。

## 3. 这个程序能在这里运行吗？

要原生运行，下面这些都必须匹配：机器指令、可执行格式、ABI、操作系统接口、**动态加载器**（dynamic loader，负责启动程序、把它和共享库连接起来的系统程序），以及库本身。比如，一个需要较新 glibc 的 Ubuntu 程序，在较老的 Rocky Linux 系统上可能运行不起来，哪怕 CPU 架构完全一样。加载器怎样找库，见 [[c-gcc-and-libraries_zh#4. 动态加载器的搜索顺序|V-A-01 GCC 与库 第 4 节]]。

```mermaid
flowchart TD
    A["应用程序二进制文件"] --> B{"ISA 和 CPU 扩展指令兼容吗？"}
    B -->|是| C{"可执行格式和 ABI 兼容吗？"}
    C -->|是| D{"操作系统接口和加载器都有吗？"}
    D -->|是| E{"需要的库和运行时都有吗？"}
    E -->|是| F["可以原生运行"]
    B -->|否| G["重新构建，或者用合适的兼容技术"]
    C -->|否| G
    D -->|否| G
    E -->|否| G
```

为正确的目标重新构建，见 [[cross-compilation-and-cpu-targets_zh|VII-I-05 针对 CPU 构建]]。兼容技术见第 4 节。

## 4. 原生、虚拟化、模拟还是容器

| 技术 | 主要思路 | 有单独的客户机内核吗？ | 能运行不同 ISA 的程序吗？ |
|---|---|---|---|
| 原生运行 | 直接运行兼容的指令 | 没有 | 不能 |
| 硬件辅助虚拟化（KVM） | 在虚拟硬件上运行一个客户机操作系统 | 有 | 通常不能 |
| 模拟 / 二进制翻译（QEMU TCG） | 翻译或模拟指令 | 取决于模式 | 能 |
| Linux 容器 | 用宿主机内核的功能把进程隔离开 | 没有 | 外来 ISA 的程序需要模拟 |

**虚拟化**（virtualization）为整个客户机操作系统提供一台虚拟机，但客户机仍然运行在同一种处理器上。**模拟**（emulation）则是把每条指令翻译过来，假装成另一种处理器，这样 ARM 代码就能在 Intel 芯片上运行，只是更慢。QEMU 两种都能做：它能模拟；配上合适的加速器（比如 KVM），它也能做虚拟化。这是两种不同的模式。

在 Linux 上，Docker 容器通常共用宿主机的 Linux 内核。在 macOS 上，Docker Desktop 把 Linux 容器放在一台 Linux 虚拟机里运行；在 Apple Silicon 上，原生的 Linux 容器平台是 `linux/arm64`。Docker 怎样选择或模拟平台，见 [[docker-multi-platform-images_zh#4. 运行另一种架构的镜像|III-B-03 多架构镜像 第 4 节]]。

## 5. 常见错误

| 错误 | 可能的原因 | 最先查什么 |
|---|---|---|
| `Exec format error` | 程序的架构不对，或者不是有效的可执行格式 | `file`、`readelf -h`、`uname -m` |
| `Illegal instruction` | 用到了这颗处理器不支持的指令（[[cpu-instruction-set-extensions_zh#5. CPU 缺少某条指令时\|VII-I-03 第 5 节]]） | `lscpu`、编译选项 |
| `wrong ELF class: ELFCLASS32` | 32 位和 64 位的库混在一起了 | `file`、`readelf -h` |
| `GLIBC_x.xx not found` | 库版本不匹配 | `ldd --version`、`readelf --version-info` |
| 软件包架构不匹配 | DEB 架构不对 | `dpkg-deb -f`、`dpkg --print-architecture` |
| `no matching manifest for linux/amd64` | 镜像里没有这个平台的版本 | `docker buildx imagetools inspect` |
| `no kernel image is available for execution on the device` | GPU 机器码和显卡不匹配（[[gpu-architecture-and-model-portability_zh#1. CPU 和 GPU 要分开检查\|VII-I-06 第 1 节]]） | 计算能力和 CUDA 构建目标 |
| `cannot execute: required file not found` | 缺少解释器或动态加载器 | `file`、`readelf -l` |
| `undefined symbol` | ABI 或库版本不匹配 | 库的版本和符号依赖 |

这些只是开始排查的地方，不是每种情况的最终解释。

## 6. 参考资料

- [x86-64 psABI](https://gitlab.com/x86-psABIs/x86-64-ABI)
- [QEMU 文档](https://www.qemu.org/docs/master/)
