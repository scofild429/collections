---
title: "VII-I-04 ABI and Binaries"
---

[[binary-compatibility-and-abi_zh|VII-I-04 中文版]] · [[systems/cpu-architecture/index|VII-I CPU architecture]] · [[cpu-architecture-overview_en|VII-I-01 CPU Architecture]]

A program can match the processor and still refuse to run. A Windows x64 `.exe` doesn't start on Linux x86-64, and an Ubuntu binary may fail on an older Rocky Linux system with the same CPU.

This page explains the layers a compiled program depends on besides the instruction set, gives a checklist for "will this binary run here?", compares the ways to run a program built for something else and lists common error messages with the first things to check. CPU extensions, the first item on the checklist, are in [[cpu-instruction-set-extensions_en|VII-I-03 CPU Extensions]].

## 1. What an ABI is

Matching the ISA alone isn't enough. The **ABI** (application binary interface) sets the binary-level rules that compiled code follows: **calling conventions** (how a function receives its arguments and returns its result), data layout, alignment, register usage and stack rules. If the ISA is the language the chip speaks, the ABI is the shared form layout: which box holds which value, so programs built separately can hand data to each other.

## 2. Executable formats and ABIs by platform

Each operating system also expects programs in its own file layout, the **executable format**, like a post office that only accepts its own envelope size:

| Platform | ISA | Executable format | Typical ABI |
|---|---|---|---|
| Ubuntu / Rocky Linux x86-64 | x86-64 | ELF | System V AMD64 |
| Linux ARM64 | AArch64 | ELF | AArch64 Linux |
| Windows x64 | x86-64 | PE | Microsoft x64 |
| Intel macOS | x86-64 | Mach-O | Darwin x86-64 |
| Apple Silicon macOS | AArch64 | Mach-O | Darwin ARM64 |

So Windows x64 and Linux x86-64 share an ISA, but the executable format, the ABI and the operating system interfaces differ.

## 3. Will this binary run here?

To run natively, a program needs all of these to match: the machine instructions, the executable format, the ABI, the operating system interfaces, the **dynamic loader** (the system program that starts the binary and connects it to its shared libraries) and the libraries themselves. For example, an Ubuntu binary that needs a newer glibc may not run on an older Rocky Linux system, even with the same CPU architecture. How the loader finds libraries is in [[c-gcc-and-libraries_en#4. Where the dynamic loader looks|V-A-01 GCC and Libraries §4]].

```mermaid
flowchart TD
    A["Application binary"] --> B{"ISA and CPU extensions compatible?"}
    B -->|Yes| C{"Executable format and ABI compatible?"}
    C -->|Yes| D{"OS interfaces and loader available?"}
    D -->|Yes| E{"Required libraries and runtimes available?"}
    E -->|Yes| F["Native execution possible"]
    B -->|No| G["Rebuild or use suitable compatibility technology"]
    C -->|No| G
    D -->|No| G
    E -->|No| G
```

Rebuilding for the right target is in [[cross-compilation-and-cpu-targets_en|VII-I-05 Building for a CPU]]. The compatibility technologies are in §4.

## 4. Native, virtualized, emulated or in a container

| Technology | Main idea | Separate guest kernel? | Different ISA? |
|---|---|---|---|
| Native execution | Run compatible instructions directly | No | No |
| Hardware-assisted virtualization (KVM) | A guest operating system on virtual hardware | Yes | Normally no |
| Emulation / binary translation (QEMU TCG) | Translate or simulate the instructions | Depends on the mode | Yes |
| Linux containers | Isolate processes with the host kernel's features | No | Needs emulation for foreign-ISA binaries |

**Virtualization** gives a whole guest operating system its own virtual machine, but the guest still runs on the same kind of processor. **Emulation** pretends to be a different processor by translating each instruction, which lets ARM code run on an Intel chip, more slowly. QEMU can do both: it emulates, and with a suitable accelerator such as KVM it also virtualizes. These are two separate modes.

On Linux, Docker containers normally share the host's Linux kernel. On macOS, Docker Desktop runs Linux containers inside a Linux virtual machine; on Apple Silicon the native Linux container platform is `linux/arm64`. How Docker picks or emulates a platform is in [[docker-multi-platform-images_en#4. Run an image for another architecture|III-B-03 Multi-Arch Images §4]].

## 5. Common errors

| Error | Possible cause | First checks |
|---|---|---|
| `Exec format error` | Wrong binary architecture or not a valid executable format | `file`, `readelf -h`, `uname -m` |
| `Illegal instruction` | CPU instructions this processor doesn't support ([[cpu-instruction-set-extensions_en#5. When the CPU lacks an instruction\|VII-I-03 §5]]) | `lscpu`, compiler flags |
| `wrong ELF class: ELFCLASS32` | A 32-bit and a 64-bit library mixed up | `file`, `readelf -h` |
| `GLIBC_x.xx not found` | Library version mismatch | `ldd --version`, `readelf --version-info` |
| Package architecture mismatch | Wrong DEB architecture | `dpkg-deb -f`, `dpkg --print-architecture` |
| `no matching manifest for linux/amd64` | The image has no variant for this platform | `docker buildx imagetools inspect` |
| `no kernel image is available for execution on the device` | GPU machine code doesn't match the card ([[gpu-architecture-and-model-portability_en#1. CPU and GPU are separate checks\|VII-I-06 §1]]) | Compute capability and CUDA build targets |
| `cannot execute: required file not found` | The interpreter or the dynamic loader is missing | `file`, `readelf -l` |
| `undefined symbol` | ABI or library version mismatch | Library versions and symbol dependencies |

These are places to start looking, not the definite explanation for every case.

## 6. References

- [x86-64 psABI](https://gitlab.com/x86-psABIs/x86-64-ABI)
- [QEMU documentation](https://www.qemu.org/docs/master/)
