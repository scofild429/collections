---
title: "VII-I-03 CPU Extensions"
---

[[cpu-instruction-set-extensions_zh|VII-I-03 中文版]] · [[systems/cpu-architecture/index|VII-I CPU architecture]] · [[cpu-architecture-overview_en|VII-I-01 CPU Architecture]]

Two processors can both be x86-64 and still not understand the same instructions. Newer chips add **instruction set extensions**: extra instructions for jobs such as vector math or encryption. A program built to use them crashes on a chip that lacks them, even when its package says `amd64`.

This page lists the common extensions, the x86-64 feature levels that group them, how to see what your CPU has and what `Illegal instruction` means. How to build a program for a chosen level is in [[cross-compilation-and-cpu-targets_en#4. Choose the CPU level with -march|VII-I-05 Building for a CPU §4]].

## 1. Common extensions

| Extension | Purpose |
|---|---|
| SSE / SSE2 / SSE4 | SIMD floating-point and integer operations |
| AVX / AVX2 | Wider vector operations |
| AVX-512 | 512-bit vector operations and related abilities |
| FMA | Fused multiply-add |
| AES-NI | Faster AES encryption |
| AMX | Tile-based matrix operations, for workloads including AI |

## 2. SIMD: one instruction, many numbers

**SIMD** (Single Instruction, Multiple Data) lets one vector instruction work on several numbers at once, like a cashier scanning a whole basket in one go. For FP32 addition, a 128-bit vector holds 4 values, a 256-bit vector 8 and a 512-bit vector 16. The real speed depends on the processor and the workload. The full table, with other number formats and the vendor caveats, is in [[hpc-peak-flops-and-roofline_en#1. SIMD and vector width|II-A-03 FLOP/s and Roofline §1]].

## 3. x86-64 feature levels

Listing every extension gets long, so x86-64 groups them into **feature levels**. A program or a whole operating system can then say "I need at least level v3".

| Level | Selected required features (not the full list) |
|---|---|
| x86-64 baseline (v1) | SSE2 and the baseline x86-64 features |
| x86-64-v2 | SSE3, SSSE3, SSE4.1, SSE4.2, POPCNT |
| x86-64-v3 | AVX, AVX2, FMA, BMI1, BMI2 |
| x86-64-v4 | Specified AVX-512 subsets |

Each higher level includes everything in the lower ones. The levels don't cover every possible extension, and they don't promise any particular speed.

Rocky Linux 10, for example, needs at least an x86-64-v3 CPU, so a virtual machine for it must offer that level ([[freeipa-overview-and-planning_en#2. What Rocky Linux 10 ships|VI-E-01 FreeIPA Overview §2]]).

## 4. See what your CPU supports

```bash
lscpu | grep Flags

grep -m1 '^flags' /proc/cpuinfo | tr ' ' '\n' | \
  grep -E '^(sse.*|avx.*|fma|aes|amx.*)$'

# On recent glibc-based x86-64 systems, inspect glibc-hwcaps:
/lib64/ld-linux-x86-64.so.2 --help
```

The first two commands list the CPU's **flags**, one short name per extension. The second keeps only the vector, FMA, AES and AMX flags. The last one asks the dynamic loader, which starts every program, which glibc-hwcaps levels it can use on this machine.

## 5. When the CPU lacks an instruction

A program that uses an instruction your CPU doesn't support can stop with:

```text
Illegal instruction (core dumped)
```

That can happen even when its package is labeled `amd64`, because the label names the ISA, not the extensions. Compare the CPU flags (§4) with what the program was built for. One way this happens is a program built for a newer CPU level than yours ([[cross-compilation-and-cpu-targets_en#4. Choose the CPU level with -march|VII-I-05 §4]]). Other errors with similar-looking causes are in [[binary-compatibility-and-abi_en#5. Common errors|VII-I-04 ABI and Binaries §5]]. In Kubernetes, a workload that needs a feature such as AVX2 may need extra node labels and affinity rules ([[k8s-scheduling-and-node-placement_en#4.1 Keep a Pod on the right CPU architecture|III-C-08 Pod Scheduling §4.1]]).

## 6. References

- [x86-64 psABI](https://gitlab.com/x86-psABIs/x86-64-ABI), which defines the feature levels
- [GCC x86 options](https://gcc.gnu.org/onlinedocs/gcc/x86-Options.html)
