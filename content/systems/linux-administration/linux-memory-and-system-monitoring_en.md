---
title: "VII-A-03 Memory Monitoring"
permalink: notes/linux_handbook/linux_memory_and_system_monitoring_en
---

[[linux-memory-and-system-monitoring_zh|VII-A-03 中文版]] · [[systems/linux-administration/index|VII-A Linux administration]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

Linux memory numbers often look alarming when nothing is wrong. This page shows how to read them, when (rarely) it makes sense to clear the cache or empty swap, and which tools show CPU and memory use. To find one particular program, see [[linux-processes-and-ports_en|VII-E-04 Processes and Ports]].

## 1. Reading free -h

```bash
free -h
```

Look at the **`available`** column, not `free`. Linux doesn't leave spare RAM sitting empty. It uses it as a **cache**, a store of recently read files that makes reading them again faster. When a program needs that memory, Linux hands it back straight away. So a big `buff/cache` number is normal and healthy.

## 2. Dropping caches

You can empty the cache by hand, but only do it for a controlled speed test or while hunting a problem:

```bash
sudo sh -c 'sync; echo 3 > /proc/sys/vm/drop_caches'
```

| Value | Drops |
|---|---|
| `1` | Page cache (file contents) |
| `2` | Dentries and inodes (the cached list of file names and file details) |
| `3` | Both |

This doesn't free any memory that programs are using. It also makes the system slower until the cache fills up again, so it's not a cleanup task to run regularly. See [kernel vm sysctls](https://docs.kernel.org/admin-guide/sysctl/vm.html).

## 3. Emptying swap

**Swap** is disk space that Linux uses as overflow when RAM runs short. Parts of memory that were moved there are slow to use again. To bring them all back into RAM:

```bash
sudo swapoff -a && sudo swapon -a
```

Only do this when `available` memory is clearly bigger than the swap in use. If it isn't, `swapoff` fails, or Linux runs out of memory and the **OOM killer** (out-of-memory killer) closes programs to free some.

## 4. System monitor tools

```bash
sudo apt install gnome-system-monitor     # GUI
sudo apt install htop btop                # terminal
```

To show CPU and RAM use in the top bar, install an extension such as **Vitals** with the *Extension Manager* app (`gnome-shell-extension-manager`). The extension has to support your exact GNOME Shell version.
