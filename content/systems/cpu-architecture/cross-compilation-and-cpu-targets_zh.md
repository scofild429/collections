---
title: "VII-I-05 针对 CPU 构建"
unlisted: true
---

[[cross-compilation-and-cpu-targets_en|VII-I-05 English]] · [[systems/cpu-architecture/index|VII-I CPU 架构]] · [[cpu-architecture-overview_zh|VII-I-01 CPU 架构]]

编译器把源代码变成某一种处理器的机器指令。这一篇先说清一次构建里涉及的几台机器分别叫什么，再把一个小 C 程序分别编译给这台 Intel 笔记本和 ARM64，最后用 `-march` 选择程序可以用哪些 CPU 扩展指令。GCC 的基础和库见 [[c-gcc-and-libraries_zh|V-A-01 GCC 与库]]；扩展指令本身见 [[cpu-instruction-set-extensions_zh|VII-I-03 CPU 扩展指令]]。

## 1. build、host 和 target

GNU 的构建工具用三个词称呼相关的机器：

| 术语 | 指的是哪个系统 |
|---|---|
| **build** | 执行构建的系统 |
| **host** | 运行构建出来的程序的系统 |
| **target** | 构建出来的工具（比如编译器）为之生成输出的系统 |

**交叉编译**（cross-compiling）就是 build 和 host 不是同一种系统：你在 Intel 笔记本上编译一个将来在 ARM64 机器上运行的程序。在日常讨论交叉编译时，人们也常把这台目标机器叫作“target”。

## 2. 一个小测试程序

保存为 `main.c`：

```c
#include <stdio.h>

int add(int a, int b) {
    return a + b;
}

int main(void) {
    printf("%d\n", add(2, 3));
    return 0;
}
```

## 3. 本机构建与为 ARM64 交叉编译

在 Intel Ubuntu 上本机编译：

```bash
gcc main.c -o main
file main
./main
```

为 ARM64 Linux 交叉编译：

```bash
sudo apt install gcc-aarch64-linux-gnu
aarch64-linux-gnu-gcc main.c -o main-arm64
file main-arm64
```

`file` 会显示 `main-arm64` 是一个 ARM64 可执行文件。它不能在 Intel x86-64 上原生运行；要在这里测试，需要模拟（[[binary-compatibility-and-abi_zh#4. 原生、虚拟化、模拟还是容器|VII-I-04 ABI 与二进制程序 第 4 节]]）。

## 4. 用 -march 选择 CPU 级别

同一个 x86-64 程序，可以按不同的 CPU 级别构建（[[cpu-instruction-set-extensions_zh#3. x86-64 功能级别|VII-I-03 功能级别 第 3 节]]）：

```bash
gcc -march=x86-64 main.c -o main-baseline
gcc -march=x86-64-v3 main.c -o main-v3
gcc -march=native main.c -o main-native
```

| 选项 | 作用 |
|---|---|
| `-march=x86-64` | 以 x86-64 基线为目标 |
| `-march=x86-64-v3` | 允许用 v3 的指令 |
| `-march=native` | 允许用构建机 CPU 上找到的功能 |
| `-mtune=native` | 针对本机 CPU 调优，但不增加允许使用的指令 |

`-march` 决定编译器可以用哪些指令，所以它决定了程序能在哪里运行。`-mtune` 只改变允许的指令怎样安排，所以不会缩小程序能运行的范围。

## 5. CPU 不一样的集群

如果一个 HPC 集群里各节点的 CPU 不一样，就选择一个所有目标节点都支持的基线，或者分别发布几个优化过的版本。在较新的机器上用 `-march=native` 构建的程序，到了较老的节点上可能报 `Illegal instruction` 而失败（[[cpu-instruction-set-extensions_zh#5. CPU 缺少某条指令时|VII-I-03 第 5 节]]）。

## 6. 参考资料

- [GCC x86 选项](https://gcc.gnu.org/onlinedocs/gcc/x86-Options.html)
