---
title: "VII.A.01 Linux 手册总览"
unlisted: true
permalink: notes/linux_handbook/linux_handbook_overview_zh
---

[[linux-handbook-overview_en|VII.A.01 English]] · [[systems/linux/administration/index|VII.A.00 Linux 系统管理]] · [[systems/linux/index|VII.A–G.– Linux 手册]]

这是我关于 **Ubuntu + GNOME 桌面**的个人参考手册：安装与修复系统、桌面、系统管理、shell、服务器、C 开发、Git 以及日常应用。本篇说明手册所针对的机器和各篇共用的约定，给出笔记地图，并按症状列出常见问题。

## 1. 本机环境与约定

本机运行 **Ubuntu 26.04 LTS、GNOME 50、Wayland**。大多数命令在 Debian 上同样适用；在其他发行版本上，软件包名、路径和默认值可能不同。

| 标记 | 含义 |
|---|---|
| `大写` 单词、`sdX`、`example.com`、`user` | **占位符**：请替换 |
| ⚠️ | 如果目标选错，会**销毁数据**或把自己锁在外面的命令 |
| **（个人）** | 我自己的按键绑定或配置，不是系统默认值 |

Ubuntu 26.04 的 GNOME **没有 Xorg 会话**，只有 Wayland。只适用于 X11 的工具（`xinput`、`setxkbmap`、`xscreensaver`）集中在 [[linux-legacy-x11-tips_zh|VII.F.05 旧版 X11 技巧]]。

## 2. 手册地图

```mermaid
flowchart LR
  A["安装与启动"] --> B["GNOME 桌面"]
  B --> C["系统管理"]
  C --> D["Shell 与命令行"]
  D --> E["网络与服务器"]
  E --> F["C 与系统编程"]
  F --> G["Git"]
  G --> H["应用程序"]
```

| 分组 | 笔记 |
|---|---|
| 安装与启动 | [[linux-disks-and-bootable-usb_zh\|VII.B.01 磁盘与启动 U 盘]]、[[linux-system-backup-and-restore_zh\|VII.B.02 备份与恢复]]、[[linux-grub-repair-and-boot-keys_zh\|VII.B.03 GRUB 修复与启动按键]] |
| GNOME 桌面 | [[gnome-keyboard-and-touchpad_zh\|VII.F.01 键盘与触控板]]、[[ubuntu-chinese-language-support_zh\|VII.F.02 中文支持]]、[[gnome-desktop-entries_zh\|VII.F.03 桌面条目]]、[[gnome-wayland-app-fixes_zh\|VII.F.04 Wayland 应用修复]]、[[linux-legacy-x11-tips_zh\|VII.F.05 旧版 X11 技巧]]、[[ubuntu-lid-close-suspend-external-monitor_zh\|VII.F.06 接外接显示器时合盖]] |
| 系统管理 | [[ubuntu-apt-package-management_zh\|VII.D.01 APT]]、[[ubuntu-pipx-python-applications_zh\|VII.D.02 pipx]]、[[ubuntu-nvidia-drivers_zh\|VII.C.02 NVIDIA 驱动]]、[[linux-hardware-devices-and-drivers_zh\|VII.C.01 PCIe 设备与 NPU]]、[[linux-hostname-and-users_zh\|VII.A.02 主机名与用户]]、[[linux-firewall-ufw-and-firewalld_zh\|IV.G.02 防火墙]]、[[linux-memory-and-system-monitoring_zh\|VII.A.03 内存与监视]]、[[linux-inotify-watch-limit_zh\|VII.A.04 inotify 上限]] |
| Shell 与命令行 | [[linux-file-management_zh\|VII.E.01 文件、链接与归档]]、[[linux-text-processing_zh\|VII.E.02 文本处理]]、[[linux-shell-redirection-and-terminal_zh\|VII.E.03 重定向与终端]]、[[linux-processes-and-ports_zh\|VII.E.04 进程与端口]]、[[linux-dropbox-ignore-with-attr_zh\|VII.E.05 Dropbox 忽略标记]] |
| 网络与服务器 | [[ubuntu-dns-resolver-configuration_zh\|IV.H.02 DNS 解析]]、[[linux-ssh-client-and-server_zh\|VI.D.02 SSH]]、[[linux-tls-certificates-in-practice_zh\|VI.B.02 TLS 证书]]、[[django-deployment-uwsgi-nginx_zh\|V.E.01 Django 部署]]；Docker 见 [[docker-engine-setup-and-usage_zh\|III.B.02 Docker Engine 安装与使用]] |
| C 与系统编程 | [[c-gcc-and-libraries_zh\|V.A.01 GCC 与库]]、[[c-makefiles_zh\|V.A.02 Makefile]]、[[linux-ipc-mechanisms_zh\|V.A.03 进程间通信与信号]]、[[c-posix-threads_zh\|V.A.04 POSIX 线程]] |
| Git | [[git-workflow-and-undo_zh\|V.D.01 Git 工作流程与撤销]]、[[github-tips-and-actions-triggers_zh\|V.D.02 GitHub 与 Actions]] |
| 应用程序 | [[linux-pdf-tools_zh\|VII.G.01 PDF 工具]]、[[linux-media-playback-and-recording_zh\|VII.G.02 媒体]]、[[linux-desktop-utilities_zh\|VII.G.03 桌面小工具]]、[[gpg-encryption-and-signing_zh\|VI.C.01 GPG]]、[[linux-encrypted-folder-gocryptfs_zh\|VI.C.02 gocryptfs]]、[[ipfs-kubo-basics_zh\|III.F.01 IPFS]] |

## 3. 按症状排查

| 症状 | 前往 |
|---|---|
| 系统无法启动 | [[linux-grub-repair-and-boot-keys_zh#1. 需要哪种修复？\|VII.B.03 GRUB 修复 §1]] |
| 登录后键盘布局被重置为英文 | [[gnome-keyboard-and-touchpad_zh#2. 把键盘布局锁定为德语\|VII.F.01 键盘 §2]] |
| 触控板右键不起作用 | [[gnome-keyboard-and-touchpad_zh#4. 触控板\|VII.F.01 触控板]]（`click-method`） |
| Emacs/Electron 应用中文字模糊或按键错误 | [[gnome-wayland-app-fixes_zh#1. 现象与原因\|VII.F.04 Wayland 应用修复 §1]] |
| Wayland 下 Electron 应用中拼音无法输入 | [[gnome-wayland-app-fixes_zh#3. Electron 与 Chromium 应用\|VII.F.04 Wayland 应用修复 §3]] |
| “System limit for number of file watchers reached” | [[linux-inotify-watch-limit_zh\|VII.A.04 inotify 上限]] |
| Dropbox 中的文件监视器（如 `quartz build --serve`）不停地重新构建 | [[linux-dropbox-ignore-with-attr_zh#4. Dropbox 如何发现标记\|VII.E.05 Dropbox 忽略标记 §4]] |
| “Could not get lock /var/lib/dpkg/lock-frontend” | [[ubuntu-apt-package-management_zh#2. 锁错误\|VII.D.01 APT §2]] |
| 开启安全启动后 NVIDIA 驱动无法加载 | [[ubuntu-nvidia-drivers_zh#2. 安全启动与 MOK 注册\|VII.C.02 NVIDIA §2]] |
| `sudo` 警告 “unable to resolve host” | [[linux-hostname-and-users_zh#1. 主机名\|VII.A.02 主机名 §1]] |
| UFW 拒绝了某端口，Docker 端口却仍可访问 | [[linux-firewall-ufw-and-firewalld_zh#4. Docker 会绕过 UFW\|IV.G.02 防火墙 §4]] |
| `getent` 和 `dig` 的结果不一致 | [[ubuntu-dns-resolver-configuration_zh#4. 检查与排错\|IV.H.02 DNS §4]] |
| SSH 密钥登录无声无息地失败 | [[linux-ssh-client-and-server_zh#1. 密钥与免密登录\|VI.D.02 SSH §1]] |
| 端口已被占用 | [[linux-processes-and-ports_zh#2. 哪个进程占用了端口\|VII.E.04 进程 §2]] |
| 接外接显示器时合盖，笔记本不挂起 | [[ubuntu-lid-close-suspend-external-monitor_zh#1. 问题\|VII.F.06 合盖 §1]] |
| 无法连接网络 | [[linux-network-troubleshooting_zh#3. 按顺序缩小故障范围\|IV.I.01 网络排错 §3]] |

## 4. 尚未编写

我在 2026-10-16 的笔记中计划了一份 Emacs 的 Markdown 配置，要求：

1. 显示代码块时标出其编程语言，
2. 在源码块中用 `C-c C-c` 执行，
3. 使用 markdown-babel 包，
4. 把 `bash` 加到 `sh` 中（让 `bash` 代码块像 shell 代码块一样运行）。
