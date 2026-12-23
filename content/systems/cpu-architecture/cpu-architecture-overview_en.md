---
title: "VII-I-01 CPU Architecture"
---

[[cpu-architecture-overview_zh|VII-I-01 中文版]] · [[systems/cpu-architecture/index|VII-I CPU architecture]]

On 64-bit Ubuntu running on an Intel Core i7, `dpkg --print-architecture` answers `amd64`, as if the processor came from AMD. That's correct: the name tells you which **instruction set** the software is built for, not who made the chip.

This page explains that answer, the layers between a program and the processor, and what "32-bit" and "64-bit" really mean. The rest of this topic shows how each tool names the architecture, what CPU extensions add, when a binary runs, how to build for another CPU and where GPUs fit in.

## 1. Why an Intel i7 reports amd64

On 64-bit Ubuntu running on an Intel Core i7:

```bash
dpkg --print-architecture   # amd64
uname -m                    # x86_64
lscpu                       # CPU model, vendor and features
```

This is correct. `amd64` is the Debian and Ubuntu name for the **package architecture**, not the CPU manufacturer. AMD developed the 64-bit extension of x86, and it still runs the older x86 programs (it's backward compatible). Intel then built a compatible architecture of its own, which it calls **Intel 64**.

**In normal software downloads, `amd64`, `x86_64` and `x64` mean the same 64-bit x86 architecture.** `arm64` and `aarch64` both mean the 64-bit ARM architecture. How each tool spells these names is in [[cpu-architecture-names_en#2. The names in each tool|VII-I-02 Architecture Names §2]].

### 1.1 How it came about

| Year | Development |
|---|---|
| 1978 | Intel 8086 starts the 16-bit x86 family. |
| 1985 | Intel 80386 brings 32-bit x86 (IA-32). |
| 2001 | Intel Itanium brings IA-64, a separate architecture. |
| 2003 | AMD Opteron brings AMD64 to market, extending x86 to 64 bits. |
| 2004 | Intel brings out compatible 64-bit x86 processors. |

> [!warning] IA-64 isn't AMD64
> IA-64 (Itanium) is neither AMD64 nor Intel 64. Don't confuse the two names.

## 2. The layers between a program and the chip

Several layers sit between the program you write and the physical processor. Each layer answers a different question, and a program runs only when every layer fits:

```mermaid
flowchart TD
    A["Application source code"] --> B["Compiler or interpreter"]
    B --> C["Executable and libraries"]
    C --> D["ABI and operating system interfaces"]
    D --> E["Instruction set architecture (ISA)"]
    E --> F["CPU microarchitecture"]
    F --> G["Physical processor hardware"]
```

| Concept | Meaning | Examples |
|---|---|---|
| Processor designer | The company that designs the CPU | Intel, AMD, Apple, NVIDIA |
| Processor product | The processor or family you buy | Core i7, Ryzen, M4, Grace |
| ISA | The instructions and behavior the processor offers to software | x86-64, AArch64, RISC-V |
| Microarchitecture | How one chip design carries out an ISA inside | Alder Lake, Zen 4, Zen 5 |
| ISA extension | Extra instructions or abilities on top of the ISA | AVX2, AVX-512, AMX, AES-NI |
| ABI | The rules compiled programs follow to work together | System V AMD64, Microsoft x64 |
| Operating system | Kernel and system software | Ubuntu, Rocky Linux, Windows, macOS |
| Software platform | An operating system plus an architecture | linux/amd64, linux/arm64 |

The **instruction set architecture** (ISA) defines *what* instructions a processor runs and how they behave. Think of it as a language the chip speaks. The **microarchitecture** defines *how* a particular processor carries out that behavior: its pipelines, caches, execution units and branch prediction. Two people can speak the same language with different accents and at different speeds; two chips can run the same ISA with different microarchitectures.

Processors that implement compatible ISAs can run the same binaries, as long as the extensions ([[cpu-instruction-set-extensions_en|VII-I-03 CPU Extensions]]) and software interfaces ([[binary-compatibility-and-abi_en|VII-I-04 ABI and Binaries]]) the binary needs are there too.

## 3. Who builds which ISA

The maker's name doesn't tell you the ISA. Intel and AMD build x86-64 chips; Apple, Qualcomm, NVIDIA and Huawei all build ARM chips:

| Designer | Example CPU | ISA |
|---|---|---|
| Intel | Core i7, Xeon | x86-64 (modern models) |
| AMD | Ryzen, EPYC | x86-64 |
| Apple | M-series | AArch64 |
| Qualcomm | Snapdragon X | AArch64 |
| NVIDIA | Grace | AArch64 |
| Huawei | Kunpeng | AArch64 |
| SiFive | RISC-V processors | RISC-V |

## 4. What 32-bit and 64-bit mean

A **register** is one of the processor's own scratch slots, the tiny storage it works in directly. A **pointer** is a value that holds a memory address. The "bits" of an architecture describe both:

| Property | Typical 32-bit environment | Typical 64-bit environment |
|---|---|---|
| General-purpose register width | 32 bits | 64 bits |
| Pointer size | 4 bytes | 8 bytes |
| Theoretical byte-addressable space | 2^32 bytes = 4 GiB | 2^64 bytes = 16 EiB |
| x86 example | IA-32 | x86-64 |
| ARM example | AArch32 | AArch64 |

The real virtual and physical address widths are usually smaller than the theoretical maximum. Some 32-bit systems can reach more than 4 GiB of physical memory with **PAE** (Physical Address Extension), and some ABIs use pointers narrower than the native register width.

A 64-bit CPU doesn't mean every instruction or variable is 64 bits, and it doesn't make the CPU twice as fast as a 32-bit one. Whether 32-bit applications run depends on the hardware, the kernel and the userspace support. On Debian and Ubuntu, 32-bit packages come through [[cpu-architecture-names_en#5. Multiarch: packages for a second architecture|VII-I-02 Multiarch §5]].

## 5. The rule to remember

**Manufacturer ≠ ISA ≠ microarchitecture ≠ ABI ≠ operating system ≠ software platform.**

When you choose software, first find the operating system and the architecture. Then check the CPU extensions, the ABI, the libraries and any accelerator (GPU) the program needs. When you distribute software, keep three kinds of portability apart: source code, binaries and container images.

| Your question | Where to read |
|---|---|
| Which name does this tool use for my architecture? | [[cpu-architecture-names_en\|VII-I-02 Architecture Names]] |
| Why does an `amd64` program say `Illegal instruction`? | [[cpu-instruction-set-extensions_en#5. When the CPU lacks an instruction\|VII-I-03 CPU Extensions §5]] |
| Will this binary run on this machine? | [[binary-compatibility-and-abi_en#3. Will this binary run here?\|VII-I-04 ABI and Binaries §3]] |
| How do I build for another CPU or an older one? | [[cross-compilation-and-cpu-targets_en\|VII-I-05 Building for a CPU]] |
| Does my GPU code match the card? | [[gpu-architecture-and-model-portability_en\|VII-I-06 GPU Portability]] |
| How does one container image serve Intel and ARM? | [[docker-multi-platform-images_en\|III-B-03 Multi-Arch Images]] |
| How do I keep a Pod off ARM nodes? | [[k8s-scheduling-and-node-placement_en#4.1 Keep a Pod on the right CPU architecture\|III-C-08 Pod Scheduling §4.1]] |

## 6. My machines

**(personal)** The native architecture or platform of each machine I use:

| Environment | Native architecture / platform |
|---|---|
| Intel i7 ThinkPad running Ubuntu | `x86_64` / `linux/amd64` |
| Mac mini M4 running macOS | AArch64 / `darwin/arm64` |
| Docker Desktop Linux VM on the M4 | `linux/arm64` |
| Proxmox guest on an x86-64 host | Usually `linux/amd64`, depending on the guest |
| Rocky Linux on an Intel/AMD server | `linux/amd64` |
| NVIDIA MX150 | Pascal GPU, compute capability 6.1 (`sm_61`) |

## 7. Check yourself

| Question | Answer |
|---|---|
| Which DEB package architecture should an Intel i7 running 64-bit Ubuntu use? | `amd64` ([[#1. Why an Intel i7 reports amd64\|VII-I-01 §1]]) |
| What's the difference between `amd64` and `aarch64`? | `amd64` is 64-bit x86; `aarch64` is 64-bit ARM ([[cpu-architecture-names_en#1. One architecture, several names\|VII-I-02 §1]]) |
| Why can't a Windows x64 executable necessarily run natively on Linux x86-64? | The executable formats, the ABI and the OS interfaces differ ([[binary-compatibility-and-abi_en#2. Executable formats and ABIs by platform\|VII-I-04 §2]]) |
| Why might an amd64 binary fail with `Illegal instruction`? | It may need instruction extensions this CPU doesn't have ([[cpu-instruction-set-extensions_en#5. When the CPU lacks an instruction\|VII-I-03 §5]]) |
| Can an ARM64 Docker image run on an Intel Linux host? | Yes, with suitable emulation or translation support; not natively ([[docker-multi-platform-images_en#4. Run an image for another architecture\|III-B-03 §4]]) |
| What's the portability risk of compiling with `-march=native`? | It may use CPU features the destination machine lacks ([[cross-compilation-and-cpu-targets_en#4. Choose the CPU level with -march\|VII-I-05 §4]]) |
| Why is an ONNX model more portable than a compiled C executable? | ONNX describes a computation graph, which a suitable hardware-specific runtime then runs ([[gpu-architecture-and-model-portability_en#3. ONNX: one model, several runtimes\|VII-I-06 §3]]) |
| How do you keep an amd64-only Pod off an ARM64 node? | Use a `kubernetes.io/arch: amd64` node selector or an equivalent affinity rule ([[k8s-scheduling-and-node-placement_en#4.1 Keep a Pod on the right CPU architecture\|III-C-08 §4.1]]) |

## 8. References

- [Debian AMD64 port](https://www.debian.org/ports/amd64/)
- [x86-64 psABI](https://gitlab.com/x86-psABIs/x86-64-ABI)
