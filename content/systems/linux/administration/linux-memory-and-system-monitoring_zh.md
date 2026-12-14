---
title: "VII.A.03 内存、缓存、交换与系统监视器"
unlisted: true
permalink: notes/linux_handbook/linux_memory_and_system_monitoring_zh
---

[[linux-memory-and-system-monitoring_en|VII.A.03 English]] · [[systems/linux/administration/index|VII.A.00 Linux 系统管理]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

本篇介绍如何正确读懂 Linux 的内存数字、在什么（很少见的）情况下清空缓存或交换区，以及查看 CPU 和内存的工具。查找特定进程见 [[linux-processes-and-ports_zh|VII.E.04 进程与端口]]。

## 1. 读懂 free -h

```bash
free -h
```

看 **`available`** 一列，而不是 `free`。Linux 把空闲内存用作文件缓存，程序需要时会自动归还，所以 `buff/cache` 很大是正常且健康的。

## 2. 清空缓存

只有在受控的基准测试或诊断时，才需要清空缓存：

```bash
sudo sh -c 'sync; echo 3 > /proc/sys/vm/drop_caches'
```

| 值 | 清空的内容 |
|---|---|
| `1` | 页缓存 |
| `2` | dentry 和 inode |
| `3` | 两者 |

这不会释放任何应用内存，而且在缓存重新填满之前系统会变慢：它不是一种维护手段。参见 [内核 vm sysctl](https://docs.kernel.org/admin-guide/sysctl/vm.html)。

## 3. 清空交换区

要把换出的页面拉回内存：

```bash
sudo swapoff -a && sudo swapon -a
```

只有当 `available` 内存明显大于已用交换空间时才这样做；否则 `swapoff` 会失败，或触发 OOM killer。

## 4. 系统监视工具

```bash
sudo apt install gnome-system-monitor     # 图形界面
sudo apt install htop btop                # 终端
```

要在顶栏显示 CPU/内存指示器，可以用 *Extension Manager* 应用（`gnome-shell-extension-manager`）安装 **Vitals** 等扩展。扩展必须支持你所用的 GNOME Shell 的确切版本。
