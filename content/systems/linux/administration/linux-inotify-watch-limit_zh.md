---
title: "VII.A.04 inotify：文件监视数上限"
unlisted: true
permalink: notes/linux_handbook/linux_inotify_watch_limit_zh
---

[[linux-inotify-watch-limit_en|VII.A.04 English]] · [[systems/linux/administration/index|VII.A.00 Linux 系统管理]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

本篇说明错误 *“System limit for number of file watchers reached”* 是什么意思、如何查看上限，以及如何用 `sysctl.d` 文件永久提高上限。

## 1. 错误及原因

编辑器、IDE 和同步工具通过 **inotify** 监视文件，而每个用户都有上限。这个错误可能对应两个不同的上限：

| 上限 | 计数对象 |
|---|---|
| `fs.inotify.max_user_watches` | 被监视的文件和目录 |
| `fs.inotify.max_user_instances` | inotify 实例（大致相当于正在监视的程序数） |

## 2. 查看当前上限

```bash
sysctl fs.inotify.max_user_watches fs.inotify.max_user_instances
```

只有上限低于实际需要时才提高。从 Linux 5.11 起，内核默认值随内存大小调整，软件包也可以设置自己的值（本机上 `localsearch` 在 `/usr/lib/sysctl.d/30-localsearch.conf` 中设为 65 536）。

## 3. 提高上限

```bash
sudo sysctl -w fs.inotify.max_user_watches=524288             # 立即生效，重启前有效
echo 'fs.inotify.max_user_watches = 524288' | sudo tee /etc/sysctl.d/99-inotify.conf
sudo sysctl -p /etc/sysctl.d/99-inotify.conf                   # 永久生效
```

开机时，所有 `sysctl.d` 目录中的文件按文件名顺序应用，所以 `99-inotify.conf` 排在 `30-localsearch.conf` 之后，以它为准。参见 [inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html)。
