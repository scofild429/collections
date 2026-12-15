---
title: "VII-I-05 Building for a CPU"
---

[[cross-compilation-and-cpu-targets_zh|VII-I-05 中文版]] · [[systems/cpu-architecture/index|VII-I CPU architecture]] · [[cpu-architecture-overview_en|VII-I-01 CPU Architecture]]

A compiler turns source code into machine instructions for one particular kind of processor. This page names the machines involved in a build, compiles a small C program for this Intel laptop and for ARM64, and uses `-march` to choose which CPU extensions the program may use. GCC basics and libraries are in [[c-gcc-and-libraries_en|V-A-01 GCC and Libraries]]; the extensions themselves are in [[cpu-instruction-set-extensions_en|VII-I-03 CPU Extensions]].

## 1. Build, host and target

GNU build tools use three words for the machines involved:

| Term | The system that … |
|---|---|
| **build** | performs the build |
| **host** | runs the resulting program |
| **target** | a generated tool, such as a compiler, produces output for |

**Cross-compiling** means the build and host systems differ: you compile on an Intel laptop a program that will run on an ARM64 machine. In everyday cross-compilation talk, people often call that destination machine the "target" too.

## 2. A small test program

Save as `main.c`:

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

## 3. Native build and cross-compiling for ARM64

Native compilation on Intel Ubuntu:

```bash
gcc main.c -o main
file main
./main
```

Cross-compile for ARM64 Linux:

```bash
sudo apt install gcc-aarch64-linux-gnu
aarch64-linux-gnu-gcc main.c -o main-arm64
file main-arm64
```

`file` shows that `main-arm64` is an ARM64 executable. It can't run natively on Intel x86-64; to try it there you need emulation ([[binary-compatibility-and-abi_en#4. Native, virtualized, emulated or in a container|VII-I-04 ABI and Binaries §4]]).

## 4. Choose the CPU level with -march

The same x86-64 program can be built for different CPU levels ([[cpu-instruction-set-extensions_en#3. x86-64 feature levels|VII-I-03 feature levels §3]]):

```bash
gcc -march=x86-64 main.c -o main-baseline
gcc -march=x86-64-v3 main.c -o main-v3
gcc -march=native main.c -o main-native
```

| Option | Effect |
|---|---|
| `-march=x86-64` | Baseline x86-64 target |
| `-march=x86-64-v3` | Allows v3 instructions |
| `-march=native` | Allows the features found on the build CPU |
| `-mtune=native` | Tunes for the local CPU without adding to the allowed instructions |

`-march` decides which instructions the compiler may use, so it decides where the program can run. `-mtune` only changes how the allowed instructions are arranged, so it doesn't narrow where the program runs.

## 5. Clusters with mixed CPUs

In an HPC cluster whose nodes have different CPUs, pick a baseline that every intended node supports, or ship separately optimized versions. A binary built with `-march=native` on a newer machine may fail on older nodes with `Illegal instruction` ([[cpu-instruction-set-extensions_en#5. When the CPU lacks an instruction|VII-I-03 §5]]).

## 6. References

- [GCC x86 options](https://gcc.gnu.org/onlinedocs/gcc/x86-Options.html)
