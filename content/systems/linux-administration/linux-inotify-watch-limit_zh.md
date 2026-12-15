---
title: "VII-A-04 inotify 监视数上限"
unlisted: true
permalink: notes/linux_handbook/linux_inotify_watch_limit_zh
---

[[linux-inotify-watch-limit_en|VII-A-04 English]] · [[systems/linux-administration/index|VII-A Linux 系统管理]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

编辑器或同步工具有时会停下来，报错 *“System limit for number of file watchers reached”*（文件监视数量达到系统上限）。这一篇讲这个错误是什么意思、怎样查看上限，以及怎样用一个 `sysctl.d` 文件把上限永久调高。

## 1. 错误及原因

编辑器、IDE 和同步工具都希望文件一有改动就马上知道。它们不会一遍遍地重新检查每个文件，而是请 Linux 来通知它们，用的是一个叫 **inotify** 的功能。它们监视的每个文件或文件夹算一个 **监视项**（watch），Linux 限制了每个用户最多能有多少个监视项。这个错误可能来自下面两个上限中的任意一个：

| 上限 | 统计的对象 |
|---|---|
| `fs.inotify.max_user_watches` | 正在监视的文件和文件夹 |
| `fs.inotify.max_user_instances` | inotify 实例（大致相当于正在监视的程序数） |

## 2. 查看当前上限

```bash
sysctl fs.inotify.max_user_watches fs.inotify.max_user_instances
```

只有上限低于你的需要时才调高。从 Linux 5.11 起，默认值会随内存大小增长，有些软件包也会设置自己的值。在这台机器上，`localsearch` 在 `/usr/lib/sysctl.d/30-localsearch.conf` 里把它设成了 65 536。

## 3. 提高上限

第一条命令立即改变上限，但只在下次重启前有效。后两条命令把它存进一个文件，这样重启后也一直有效：

```bash
sudo sysctl -w fs.inotify.max_user_watches=524288             # 立即生效，重启前有效
echo 'fs.inotify.max_user_watches = 524288' | sudo tee /etc/sysctl.d/99-inotify.conf
sudo sysctl -p /etc/sysctl.d/99-inotify.conf                   # 永久生效
```

开机时，Linux 按文件名顺序读取每个 `sysctl.d` 文件夹里的文件。`99-inotify.conf` 排在 `30-localsearch.conf` 后面，所以你的值最后生效，以它为准。参见 [inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html)。
