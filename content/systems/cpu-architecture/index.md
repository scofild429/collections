---
title: "VII-I CPU architecture"
cssclasses: [reading-index]
---

Find out why an Intel laptop reports `amd64`, why one processor has different names in different tools, and what decides whether a program built somewhere else runs on your machine. The notes go from the instruction set and its extensions to the ABI, cross-compiling and GPU code.

- **[[cpu-architecture-overview_en|VII-I-01 CPU Architecture]]** — See why an Intel i7 reports `amd64`, tell the ISA from the microarchitecture and the ABI, and check what 32-bit and 64-bit mean. Its question table points to the note for each problem. [[cpu-architecture-overview_zh|VII-I-01 CPU 架构]]
- **[[cpu-architecture-names_en|VII-I-02 Architecture Names]]** — Match `amd64`, `x86_64`, `x64` and `aarch64` across Debian, RPM, Docker, compilers and Kubernetes. Check your own machine layer by layer and add a second package architecture with Multiarch.
- **[[cpu-instruction-set-extensions_en|VII-I-03 CPU Extensions]]** — Compare AVX2, AVX-512 and the x86-64 levels v1 to v4, list your CPU's flags and trace an `Illegal instruction` crash. Vector widths are worked out in [[hpc-peak-flops-and-roofline_en#1. SIMD and vector width|II-A-03 FLOP/s and Roofline §1]].
- **[[binary-compatibility-and-abi_en|VII-I-04 ABI and Binaries]]** — Check whether a binary will run here, compare virtualization, emulation and containers, and look up common error messages. How Docker picks or emulates a platform is in [[docker-multi-platform-images_en|III-B-03 Multi-Arch Images]].
- **[[cross-compilation-and-cpu-targets_en|VII-I-05 Building for a CPU]]** — Cross-compile a small C program for ARM64 and pick a safe `-march` level for a cluster with mixed CPUs. If GCC is new to you, start with [[c-gcc-and-libraries_en|V-A-01 GCC and Libraries]].
- **[[gpu-architecture-and-model-portability_en|VII-I-06 GPU Portability]]** — Match GPU code to the card's compute capability and see why an ONNX model travels further than a compiled program. The driver itself is in [[ubuntu-nvidia-drivers_en|VII-C-02 NVIDIA Drivers]].
