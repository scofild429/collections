---
title: "VII.A.03 Memory, Caches, Swap and System Monitors"
permalink: notes/linux_handbook/linux_memory_and_system_monitoring_en
---

[[linux-memory-and-system-monitoring_zh|VII.A.03 中文版]] · [[systems/linux/administration/index|VII.A.00 Linux administration]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

How to read Linux memory figures correctly, when (rarely) to drop caches or empty swap, and the tools for watching CPU and memory. Finding a specific process is in [[linux-processes-and-ports_en|VII.E.04 Processes and Ports]].

## 1. Reading free -h

```bash
free -h
```

Look at the **`available`** column, not `free`. Linux uses idle RAM as file cache and gives it back automatically when programs need it, so a large `buff/cache` is normal and healthy.

## 2. Dropping caches

For a controlled benchmark or diagnosis only, you can drop the caches:

```bash
sudo sh -c 'sync; echo 3 > /proc/sys/vm/drop_caches'
```

| Value | Drops |
|---|---|
| `1` | Page cache |
| `2` | Dentries and inodes |
| `3` | Both |

This frees no application memory and slows the system down until the cache refills: it is not maintenance. See [kernel vm sysctls](https://docs.kernel.org/admin-guide/sysctl/vm.html).

## 3. Emptying swap

To pull swapped-out pages back into RAM:

```bash
sudo swapoff -a && sudo swapon -a
```

Only do this when `available` memory is clearly larger than the swap in use; otherwise `swapoff` fails or triggers the OOM killer.

## 4. System monitor tools

```bash
sudo apt install gnome-system-monitor     # GUI
sudo apt install htop btop                # terminal
```

For a top-bar CPU/RAM indicator, install an extension such as **Vitals** with the *Extension Manager* app (`gnome-shell-extension-manager`). Extensions must support your exact GNOME Shell version.
