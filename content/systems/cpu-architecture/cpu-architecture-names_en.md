---
title: "VII-I-02 Architecture Names"
---

[[cpu-architecture-names_zh|VII-I-02 中文版]] · [[systems/cpu-architecture/index|VII-I CPU architecture]] · [[cpu-architecture-overview_en|VII-I-01 CPU Architecture]]

The same processor goes by different names depending on who's asking: Debian says `amd64`, the Linux kernel says `x86_64` and Windows says `x64`. This page lines up those names, shows the commands that report each one on your machine and explains the architecture part of a Debian package name. It ends with **Multiarch**, which lets you install packages for a second architecture. Why one chip has several names is in [[cpu-architecture-overview_en#1. Why an Intel i7 reports amd64|VII-I-01 CPU Architecture §1]].

## 1. One architecture, several names

| ISA / environment | Debian / Ubuntu | Linux `uname -m` | Docker architecture / variant |
|---|---|---|---|
| 64-bit x86 | `amd64` | `x86_64` | `amd64` |
| 32-bit x86 | `i386` | `i386` / `i686` | `386` |
| 64-bit ARM | `arm64` | `aarch64` | `arm64` |
| 32-bit ARM hard-float (ARMv7 example) | `armhf` | `armv7l` | `arm/v7` |
| 64-bit RISC-V | `riscv64` | `riscv64` | `riscv64` |
| 64-bit PowerPC little-endian | `ppc64el` | `ppc64le` | `ppc64le` |
| IBM Z | `s390x` | `s390x` | `s390x` |

These mappings are typical. Two matching names don't promise that the programs' userspace ABI matches too ([[binary-compatibility-and-abi_en#1. What an ABI is|VII-I-04 ABI and Binaries §1]]).

## 2. The names in each tool

Every tool picked its own spelling. For the two architectures you'll meet most:

| Environment | x86-64 | AArch64 |
|---|---|---|
| Debian packages | `amd64` | `arm64` |
| RPM packages | `x86_64` | `aarch64` |
| Docker / OCI platform | `linux/amd64` | `linux/arm64` |
| Go architecture | `amd64` | `arm64` |
| Rust Linux target | `x86_64-unknown-linux-gnu` | `aarch64-unknown-linux-gnu` |
| GCC Linux target | `x86_64-linux-gnu` | `aarch64-linux-gnu` |
| Python Linux wheel architecture | `x86_64` | `aarch64` |
| macOS architecture | `x86_64` | `arm64` |
| Windows | `x64` | `ARM64` |
| Kubernetes node architecture | `amd64` | `arm64` |

## 3. Check your own system

Each command looks at a different layer, so the answers use different names even on one machine:

| Command | What it reports |
|---|---|
| `lscpu` | CPU model, vendor, architecture and features |
| `uname -m` | The machine architecture the running system reports |
| `dpkg --print-architecture` | The main Debian package architecture |
| `dpkg --print-foreign-architectures` | Extra package architectures you've enabled (§5) |
| `getconf LONG_BIT` | The width of the C type `long` in the current userspace |
| `gcc -dumpmachine` | The GCC target name (target tuple) |
| `file /bin/bash` | The executable format and architecture of a program |
| `readelf -h /bin/bash` | The ELF header of a program |
| `ldd --version` | The glibc version, on glibc-based systems |

### 3.1 Lab: inspect an Intel Ubuntu machine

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

Typical results, if the tools are installed: `GenuineIntel`, `x86_64`, `amd64`, `64`, ELF x86-64 and `x86_64-linux-gnu`. They describe different layers of the same system.

## 4. Architecture in Debian package names

A `.deb` file name ends with the architecture it was built for:

| File name ending | Meaning |
|---|---|
| `_amd64.deb` | 64-bit x86 package |
| `_arm64.deb` | 64-bit ARM package |
| `_i386.deb` | 32-bit x86 package |
| `_all.deb` | The contents don't depend on the architecture |

To read the architecture from the package itself rather than its name:

```bash
dpkg-deb -f application.deb Architecture
```

You'll also see the architecture in repository setup lines. In Docker's APT repository configuration, `$(dpkg --print-architecture)` is shell **command substitution**: the shell runs the command and puts its answer in its place. It gives `amd64` on typical Intel/AMD Ubuntu systems and `arm64` on ARM64 Ubuntu systems. The full setup is in [[docker-engine-setup-and-usage_en#1.2 Install from Docker's repository|III-B-01 Docker Engine §1.2]].

## 5. Multiarch: packages for a second architecture

Debian **Multiarch** lets you install compatible packages for another architecture alongside the native ones, if the repositories and the package metadata support it. A common use is running 32-bit x86 programs on a 64-bit x86 system.

```bash
# Optional example: enable i386 packages on an amd64 system.
sudo dpkg --add-architecture i386
sudo apt update
dpkg --print-foreign-architectures
```

Don't enable extra architectures without a reason. Multiarch doesn't emulate a CPU by itself: enabling `arm64` on an Intel machine doesn't make ARM programs run there. Modern Ubuntu releases may also offer only part of the i386 packages. Everyday APT commands are in [[ubuntu-apt-package-management_en|VII-D-01 APT Packages]].

## 6. References

- [Debian Multiarch HOWTO](https://wiki.debian.org/Multiarch/HOWTO)
- [Debian AMD64 port](https://www.debian.org/ports/amd64/)
