---
title: "VII-A-03 内存与系统监视"
unlisted: true
permalink: notes/linux_handbook/linux_memory_and_system_monitoring_zh
---

[[linux-memory-and-system-monitoring_en|VII-A-03 English]] · [[systems/linux-administration/index|VII-A Linux 系统管理]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

Linux 的内存数字经常看起来很吓人，其实一切正常。这一篇讲怎样读懂这些数字、什么时候（很少）才值得清空缓存或交换区，以及哪些工具能查看 CPU 和内存用量。要找某一个具体的程序，见 [[linux-processes-and-ports_zh|VII-E-04 进程与端口]]。

## 1. 读懂 free -h

```bash
free -h
```

看 **`available`**（可用）这一列，而不是 `free`（空闲）。Linux 不会让多余的内存闲着，而是把它当作 **缓存**（cache）：把最近读过的文件放在内存里，下次再读就更快。程序一需要这些内存，Linux 马上就会释放给它。所以 `buff/cache` 很大是正常、健康的。

## 2. 清空缓存

你可以手动清空缓存，但只在做受控的速度测试或排查问题时才这样做：

```bash
sudo sh -c 'sync; echo 3 > /proc/sys/vm/drop_caches'
```

| 值 | 清空的内容 |
|---|---|
| `1` | 页缓存（文件内容） |
| `2` | dentry 和 inode（缓存起来的文件名列表和文件信息） |
| `3` | 两者都清 |

这不会释放任何程序正在用的内存。而且在缓存重新填满之前，系统会变慢，所以这不是一项该定期做的清理工作。参见 [内核 vm sysctl](https://docs.kernel.org/admin-guide/sysctl/vm.html)。

## 3. 清空交换区

**交换区**（swap）是一块硬盘空间，内存不够时 Linux 用它来临时存放数据。移到那里的内容，再次使用时会很慢。要把它们全部移回内存：

```bash
sudo swapoff -a && sudo swapon -a
```

只有当 `available` 内存明显大于已用的交换空间时才这样做。否则 `swapoff` 会失败，或者 Linux 内存耗尽，由 **OOM killer**（内存耗尽时负责终止程序的机制）关掉一些程序来腾出内存。

## 4. 系统监视工具

```bash
sudo apt install gnome-system-monitor     # 图形界面
sudo apt install htop btop                # 终端
```

要在顶栏显示 CPU 和内存用量，可以用 *Extension Manager* 应用（`gnome-shell-extension-manager`）安装 **Vitals** 之类的扩展。扩展必须支持你正在使用的确切 GNOME Shell 版本。
