---
title: "VII-I-02 架构名称"
unlisted: true
---

[[cpu-architecture-names_en|VII-I-02 English]] · [[systems/cpu-architecture/index|VII-I CPU 架构]] · [[cpu-architecture-overview_zh|VII-I-01 CPU 架构]]

同一个处理器，问的人不同，叫法也不同：Debian 说 `amd64`，Linux 内核说 `x86_64`，Windows 说 `x64`。这一篇把这些名字整理成对照表，给出在你的机器上查看每个名字的命令，并解释 Debian 软件包名里的架构部分。最后讲 **Multiarch**，它让你能安装另一种架构的软件包。为什么一块芯片有好几个名字，见 [[cpu-architecture-overview_zh#1. 为什么 Intel i7 显示 amd64|VII-I-01 CPU 架构 第 1 节]]。

## 1. 同一种架构，好几个名字

| ISA / 环境 | Debian / Ubuntu | Linux `uname -m` | Docker 架构 / 变体 |
|---|---|---|---|
| 64 位 x86 | `amd64` | `x86_64` | `amd64` |
| 32 位 x86 | `i386` | `i386` / `i686` | `386` |
| 64 位 ARM | `arm64` | `aarch64` | `arm64` |
| 32 位 ARM 硬浮点（以 ARMv7 为例） | `armhf` | `armv7l` | `arm/v7` |
| 64 位 RISC-V | `riscv64` | `riscv64` | `riscv64` |
| 64 位 PowerPC 小端 | `ppc64el` | `ppc64le` | `ppc64le` |
| IBM Z | `s390x` | `s390x` | `s390x` |

这些对应关系是常见情况。名字一致，不代表程序的用户空间 ABI 也一致（[[binary-compatibility-and-abi_zh#1. ABI 是什么|VII-I-04 ABI 与二进制程序 第 1 节]]）。

## 2. 各个工具里的名字

每个工具都有自己的写法。下面是你最常遇到的两种架构：

| 环境 | x86-64 | AArch64 |
|---|---|---|
| Debian 软件包 | `amd64` | `arm64` |
| RPM 软件包 | `x86_64` | `aarch64` |
| Docker / OCI 平台 | `linux/amd64` | `linux/arm64` |
| Go 架构 | `amd64` | `arm64` |
| Rust Linux 目标 | `x86_64-unknown-linux-gnu` | `aarch64-unknown-linux-gnu` |
| GCC Linux 目标 | `x86_64-linux-gnu` | `aarch64-linux-gnu` |
| Python Linux wheel 架构 | `x86_64` | `aarch64` |
| macOS 架构 | `x86_64` | `arm64` |
| Windows | `x64` | `ARM64` |
| Kubernetes 节点架构 | `amd64` | `arm64` |

## 3. 查看你自己的系统

每条命令看的是不同的一层，所以即使在同一台机器上，答案里的名字也会不一样：

| 命令 | 它报告什么 |
|---|---|
| `lscpu` | CPU 型号、厂商、架构和功能 |
| `uname -m` | 正在运行的系统报告的机器架构 |
| `dpkg --print-architecture` | Debian 的主软件包架构 |
| `dpkg --print-foreign-architectures` | 你另外启用的软件包架构（第 5 节） |
| `getconf LONG_BIT` | 当前用户空间里 C 类型 `long` 的宽度 |
| `gcc -dumpmachine` | GCC 的目标名（target tuple） |
| `file /bin/bash` | 一个程序的可执行格式和架构 |
| `readelf -h /bin/bash` | 一个程序的 ELF 文件头 |
| `ldd --version` | glibc 版本（用 glibc 的系统上） |

### 3.1 实验：检查一台 Intel Ubuntu 机器

```bash
echo '=== CPU ==='
lscpu | grep -E 'Architecture|Vendor ID|Model name'
echo '=== Kernel ==='
uname -m
echo '=== Package architecture ==='
dpkg --print-architecture
echo '=== Userspace ==='
getconf LONG_BIT
echo '=== Executable ==='
file /bin/bash
readelf -h /bin/bash
echo '=== Compiler ==='
gcc -dumpmachine
echo '=== Runtime ==='
ldd --version | head -n 1
```

典型结果（如果已安装这些工具）：`GenuineIntel`、`x86_64`、`amd64`、`64`、ELF x86-64 和 `x86_64-linux-gnu`。它们描述的是同一个系统的不同层。

## 4. Debian 包名里的架构

`.deb` 文件名的结尾写着它是为哪种架构构建的：

| 文件名结尾 | 意思 |
|---|---|
| `_amd64.deb` | 64 位 x86 软件包 |
| `_arm64.deb` | 64 位 ARM 软件包 |
| `_i386.deb` | 32 位 x86 软件包 |
| `_all.deb` | 内容和架构无关 |

要从软件包本身、而不是从文件名读出架构：

```bash
dpkg-deb -f application.deb Architecture
```

在软件源的配置行里也会看到架构。在 Docker 的 APT 软件源配置里，`$(dpkg --print-architecture)` 是 shell 的 **命令替换**（command substitution）：shell 先运行这条命令，再用它的输出替换原处的内容。在常见的 Intel/AMD Ubuntu 系统上它输出 `amd64`，在 ARM64 Ubuntu 系统上输出 `arm64`。完整的配置步骤见 [[docker-engine-setup-and-usage_zh#1.2 从 Docker 的软件源安装|III-B-01 Docker Engine 第 1.2 节]]。

## 5. Multiarch：装第二种架构的软件包

Debian 的 **Multiarch** 让你在原生软件包之外，再安装另一种架构的兼容软件包，前提是软件源和软件包的元数据支持。常见的用法是在 64 位 x86 系统上运行 32 位 x86 程序。

```bash
# 可选示例：在 amd64 系统上启用 i386 软件包。
sudo dpkg --add-architecture i386
sudo apt update
dpkg --print-foreign-architectures
```

没有必要就不要启用额外的架构。Multiarch 本身不模拟 CPU：在 Intel 机器上启用 `arm64`，并不会让 ARM 程序在这里运行起来。较新的 Ubuntu 版本也可能只提供一部分 i386 软件包。日常的 APT 命令见 [[ubuntu-apt-package-management_zh|VII-D-01 APT 软件包管理]]。

## 6. 参考资料

- [Debian Multiarch HOWTO](https://wiki.debian.org/Multiarch/HOWTO)
- [Debian AMD64 移植](https://www.debian.org/ports/amd64/)
