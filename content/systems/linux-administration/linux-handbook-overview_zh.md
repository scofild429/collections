---
title: "VII-A-01 Linux 手册总览"
unlisted: true
permalink: notes/linux_handbook/linux_handbook_overview_zh
---

[[linux-handbook-overview_en|VII-A-01 English]] · [[systems/linux-administration/index|VII-A Linux 系统管理]] · [[systems/index|VII 操作系统]]

这是我自己用的 **Ubuntu + GNOME 桌面** 手册。内容包括安装和修复系统、桌面、日常维护、在终端里工作、运行服务器、写 C 程序、Git，以及日常用的应用。这一篇先介绍我的机器和手册各篇共用的约定，然后给出一张各篇的地图和一份问题清单，让你能直接跳到解决办法。

## 1. 本机环境与约定

这台机器运行的是 **Ubuntu 26.04 LTS、GNOME 50、Wayland**。大多数命令在 Debian 上也能用。换了别的版本，软件包名、文件位置和默认设置可能会不一样。

| 标记 | 含义 |
|---|---|
| `大写` 单词、`sdX`、`example.com`、`user` | **占位符**：换成你自己的值 |
| ⚠️ | 如果对象选错，会**清除数据**或把你自己锁在外面的命令 |
| **（个人）** | 我自己的快捷键或设置，不是系统默认的做法 |

在 Ubuntu 26.04 上，GNOME **只能运行在 Wayland 上**，Wayland 是较新的显示系统。较老的 X11 会话（Xorg）已经被移除。只能在 X11 下使用的工具（`xinput`、`setxkbmap`、`xscreensaver`）都收录在 [[linux-legacy-x11-tips_zh|VII-F-06 旧版 X11 技巧]]。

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

手册从设置电脑开始，一直讲到在电脑上使用各种应用。下面每一组列出它包含的各篇：

| 分组 | 笔记 |
|---|---|
| 安装与启动 | [[linux-disks-and-bootable-usb_zh\|VII-B-01 磁盘与启动 U 盘]]、[[linux-system-backup-and-restore_zh\|VII-B-02 备份与恢复]]、[[linux-grub-repair-and-boot-keys_zh\|VII-B-03 GRUB 修复与启动按键]] |
| GNOME 桌面 | [[gnome-keyboard-and-touchpad_zh\|VII-F-01 键盘与触控板]]、[[ubuntu-chinese-language-support_zh\|VII-F-02 中文支持]]、[[gnome-desktop-entries_zh\|VII-F-03 桌面条目]]、[[gnome-wayland-app-fixes_zh\|VII-F-04 Wayland 应用修复]]、[[ubuntu-lid-close-suspend-external-monitor_zh\|VII-F-05 接外接显示器时合盖]]、[[linux-legacy-x11-tips_zh\|VII-F-06 旧版 X11 技巧]] |
| 系统管理 | [[ubuntu-apt-package-management_zh\|VII-D-01 APT]]、[[ubuntu-pipx-python-applications_zh\|VII-D-02 pipx]]、[[ubuntu-nvidia-drivers_zh\|VII-C-02 NVIDIA 驱动]]、[[linux-hardware-devices-and-drivers_zh\|VII-C-01 PCIe 设备与 NPU]]、[[linux-hostname-and-users_zh\|VII-A-02 主机名与用户]]、[[linux-firewall-ufw-and-firewalld_zh\|IV-F-02 防火墙]]、[[linux-memory-and-system-monitoring_zh\|VII-A-03 内存与监视]]、[[linux-inotify-watch-limit_zh\|VII-A-04 inotify 上限]] |
| Shell 与命令行 | [[linux-file-management_zh\|VII-E-01 文件、链接与归档]]、[[linux-text-processing_zh\|VII-E-02 文本处理]]、[[linux-shell-redirection-and-terminal_zh\|VII-E-03 重定向与终端]]、[[linux-processes-and-ports_zh\|VII-E-04 进程与端口]]、[[linux-dropbox-ignore-with-attr_zh\|VII-E-05 Dropbox 忽略标记]] |
| 网络与服务器 | [[ubuntu-dns-resolver-configuration_zh\|IV-I-02 DNS 解析]]、[[linux-ssh-client-and-server_zh\|VI-D-02 SSH]]、[[linux-tls-certificates-in-practice_zh\|VI-B-02 TLS 证书]]、[[django-deployment-uwsgi-nginx_zh\|V-E-01 Django 部署]]；Docker 见 [[docker-engine-setup-and-usage_zh\|III-B-01 Docker Engine 安装与使用]] |
| C 与系统编程 | [[c-gcc-and-libraries_zh\|V-A-01 GCC 与库]]、[[c-makefiles_zh\|V-A-02 Makefile]]、[[linux-ipc-mechanisms_zh\|V-A-03 进程间通信与信号]]、[[c-posix-threads_zh\|V-A-04 POSIX 线程]] |
| Git | [[git-workflow-and-undo_zh\|V-D-01 Git 工作流程与撤销]]、[[github-tips-and-actions-triggers_zh\|V-D-02 GitHub 与 Actions]] |
| 应用程序 | [[linux-pdf-tools_zh\|VII-G-01 PDF 工具]]、[[linux-media-playback-and-recording_zh\|VII-G-02 媒体]]、[[linux-desktop-utilities_zh\|VII-G-03 桌面小工具]]、[[gpg-encryption-and-signing_zh\|VI-C-01 GPG]]、[[linux-encrypted-folder-gocryptfs_zh\|VI-C-02 gocryptfs]]、[[ipfs-kubo-basics_zh\|III-F-01 IPFS]] |

## 3. 按症状排查

在左边一栏找到你遇到的情况，再点击链接查看解决办法。

| 症状 | 前往 |
|---|---|
| 电脑无法启动 | [[linux-grub-repair-and-boot-keys_zh#1. 需要哪种修复？\|VII-B-03 GRUB 修复 §1]] |
| 登录后键盘布局变回了英文 | [[gnome-keyboard-and-touchpad_zh#2. 把键盘布局锁定为德语\|VII-F-01 键盘 §2]] |
| 触控板右键不起作用 | [[gnome-keyboard-and-touchpad_zh#4. 触控板\|VII-F-01 触控板]]（`click-method`） |
| Emacs/Electron 应用里文字模糊或按键不对 | [[gnome-wayland-app-fixes_zh#1. 现象与原因\|VII-F-04 Wayland 应用修复 §1]] |
| Wayland 下 Electron 应用里无法输入拼音 | [[gnome-wayland-app-fixes_zh#3. Electron 与 Chromium 应用\|VII-F-04 Wayland 应用修复 §3]] |
| “System limit for number of file watchers reached” | [[linux-inotify-watch-limit_zh\|VII-A-04 inotify 上限]] |
| 监视文件变化的工具（比如 `quartz build --serve`）在 Dropbox 文件夹里不停地重新构建 | [[linux-dropbox-ignore-with-attr_zh#4. Dropbox 如何发现标记\|VII-E-05 Dropbox 忽略标记 §4]] |
| “Could not get lock /var/lib/dpkg/lock-frontend” | [[ubuntu-apt-package-management_zh#2. 锁错误\|VII-D-01 APT §2]] |
| 开着安全启动时 NVIDIA 驱动加载不了 | [[ubuntu-nvidia-drivers_zh#2. 安全启动与 MOK 注册\|VII-C-02 NVIDIA §2]] |
| `sudo` 警告 “unable to resolve host” | [[linux-hostname-and-users_zh#1. 主机名\|VII-A-02 主机名 §1]] |
| UFW 防火墙拦截了某个端口，Docker 的这个端口却仍然能访问 | [[linux-firewall-ufw-and-firewalld_zh#4. Docker 会绕过 UFW\|IV-F-02 防火墙 §4]] |
| 同一个名字，`getent` 和 `dig` 给出的地址不一样 | [[ubuntu-dns-resolver-configuration_zh#4. 检查与排错\|IV-I-02 DNS §4]] |
| 用 SSH 密钥登录失败，却不显示原因 | [[linux-ssh-client-and-server_zh#1. 密钥与免密登录\|VI-D-02 SSH §1]] |
| 端口已被占用 | [[linux-processes-and-ports_zh#2. 哪个进程占用了端口\|VII-E-04 进程 §2]] |
| 插着外接显示器合上盖子，笔记本不睡眠 | [[ubuntu-lid-close-suspend-external-monitor_zh#1. 问题\|VII-F-05 合盖 §1]] |
| 连不上网 | [[linux-network-troubleshooting_zh#3. 按顺序缩小故障范围\|IV-J-01 网络排错 §3]] |

## 4. 尚未编写

我在 2026-10-16 的笔记里计划写一份处理 Markdown 文件的 Emacs 配置，要做到：

1. 显示每个代码块时标出它的编程语言；
2. 在代码块里按 `C-c C-c` 就能运行它；
3. 使用 markdown-babel 包；
4. 把 `bash` 加到 `sh` 中（让 `bash` 代码块像 shell 代码块一样运行）。
