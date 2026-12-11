---
title: "Linux 手册总览"
unlisted: true
---

# Linux 手册总览

English version: [[Linux_Handbook_Overview_EN]] · 索引：[[Notes/Linux_Handbook/index|Linux 手册]]

这是我关于 **Ubuntu + GNOME 桌面**的个人参考手册：安装与修复系统、桌面、系统管理、shell、服务器、C 开发、Git 以及日常应用。本篇说明手册所针对的机器和各篇共用的约定，给出笔记地图，并按症状列出常见问题。

## 1. 本机环境与约定

本机运行 **Ubuntu 26.04 LTS、GNOME 50、Wayland**。大多数命令在 Debian 上同样适用；在其他发行版本上，软件包名、路径和默认值可能不同。

| 标记 | 含义 |
|---|---|
| `大写` 单词、`sdX`、`example.com`、`user` | **占位符**：请替换 |
| ⚠️ | 如果目标选错，会**销毁数据**或把自己锁在外面的命令 |
| **(personal)** | 我自己的按键绑定或配置，不是系统默认值 |

Ubuntu 26.04 的 GNOME **没有 Xorg 会话**，只有 Wayland。只适用于 X11 的工具（`xinput`、`setxkbmap`、`xscreensaver`）集中在 [[Linux_Legacy_X11_Tips_ZH|旧版 X11 技巧]]。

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
| 安装与启动 | [[Linux_Disks_and_Bootable_USB_ZH\|磁盘与启动 U 盘]]、[[Linux_System_Backup_and_Restore_ZH\|备份与恢复]]、[[Linux_GRUB_Repair_and_Boot_Keys_ZH\|GRUB 修复与启动按键]] |
| GNOME 桌面 | [[GNOME_Keyboard_and_Touchpad_ZH\|键盘与触控板]]、[[Ubuntu_Chinese_Language_Support_ZH\|中文支持]]、[[GNOME_Desktop_Entries_ZH\|桌面条目]]、[[GNOME_Wayland_App_Fixes_ZH\|Wayland 应用修复]]、[[Linux_Legacy_X11_Tips_ZH\|旧版 X11 技巧]]、[[Ubuntu_Lid_Close_Suspend_External_Monitor_ZH\|接外接显示器时合盖]] |
| 系统管理 | [[Ubuntu_APT_Package_Management_ZH\|APT]]、[[Ubuntu_pipx_Python_Applications_ZH\|pipx]]、[[Ubuntu_NVIDIA_Drivers_ZH\|NVIDIA 驱动]]、[[Linux_Hardware_Devices_and_Drivers_ZH\|PCIe 设备与 NPU]]、[[Linux_Hostname_and_Users_ZH\|主机名与用户]]、[[Linux_Firewall_UFW_and_firewalld_ZH\|防火墙]]、[[Linux_Memory_and_System_Monitoring_ZH\|内存与监视]]、[[Linux_inotify_Watch_Limit_ZH\|inotify 上限]] |
| Shell 与命令行 | [[Linux_File_Management_ZH\|文件、链接与归档]]、[[Linux_Text_Processing_ZH\|文本处理]]、[[Linux_Shell_Redirection_and_Terminal_ZH\|重定向与终端]]、[[Linux_Processes_and_Ports_ZH\|进程与端口]]、[[Linux_Dropbox_Ignore_with_attr_ZH\|Dropbox 忽略标记]] |
| 网络与服务器 | [[Ubuntu_DNS_Resolver_Configuration_ZH\|DNS 解析]]、[[Linux_SSH_Client_and_Server_ZH\|SSH]]、[[Linux_TLS_Certificates_in_Practice_ZH\|TLS 证书]]、[[Django_Deployment_uWSGI_Nginx_ZH\|Django 部署]]；Docker 见 [[Docker_Engine_Setup_and_Usage_ZH\|Docker Engine 安装与使用]] |
| C 与系统编程 | [[C_GCC_and_Libraries_ZH\|GCC 与库]]、[[C_Makefiles_ZH\|Makefile]]、[[Linux_IPC_Mechanisms_ZH\|进程间通信与信号]]、[[C_POSIX_Threads_ZH\|POSIX 线程]] |
| Git | [[Git_Workflow_and_Undo_ZH\|Git 工作流程与撤销]]、[[GitHub_Tips_and_Actions_Triggers_ZH\|GitHub 与 Actions]] |
| 应用程序 | [[Linux_PDF_Tools_ZH\|PDF 工具]]、[[Linux_Media_Playback_and_Recording_ZH\|媒体]]、[[Linux_Desktop_Utilities_ZH\|桌面小工具]]、[[GPG_Encryption_and_Signing_ZH\|GPG]]、[[Linux_Encrypted_Folder_gocryptfs_ZH\|gocryptfs]]、[[IPFS_Kubo_Basics_ZH\|IPFS]] |

## 3. 按症状排查

| 症状 | 前往 |
|---|---|
| 系统无法启动 | [[Linux_GRUB_Repair_and_Boot_Keys_ZH#1. 需要哪种修复？\|GRUB 修复 §1]] |
| 登录后键盘布局被重置为英文 | [[GNOME_Keyboard_and_Touchpad_ZH#2. 把键盘布局锁定为德语\|键盘 §2]] |
| 触控板右键不起作用 | [[GNOME_Keyboard_and_Touchpad_ZH#4. 触控板\|触控板]]（`click-method`） |
| Emacs/Electron 应用中文字模糊或按键错误 | [[GNOME_Wayland_App_Fixes_ZH#1. 现象与原因\|Wayland 应用修复 §1]] |
| Wayland 下 Electron 应用中拼音无法输入 | [[GNOME_Wayland_App_Fixes_ZH#3. Electron 与 Chromium 应用\|Wayland 应用修复 §3]] |
| “System limit for number of file watchers reached” | [[Linux_inotify_Watch_Limit_ZH\|inotify 上限]] |
| Dropbox 中的文件监视器（如 `quartz build --serve`）不停地重新构建 | [[Linux_Dropbox_Ignore_with_attr_ZH#4. Dropbox 如何发现标记\|Dropbox 忽略标记 §4]] |
| “Could not get lock /var/lib/dpkg/lock-frontend” | [[Ubuntu_APT_Package_Management_ZH#2. 锁错误\|APT §2]] |
| 开启安全启动后 NVIDIA 驱动无法加载 | [[Ubuntu_NVIDIA_Drivers_ZH#2. 安全启动与 MOK 注册\|NVIDIA §2]] |
| `sudo` 警告 “unable to resolve host” | [[Linux_Hostname_and_Users_ZH#1. 主机名\|主机名 §1]] |
| UFW 拒绝了某端口，Docker 端口却仍可访问 | [[Linux_Firewall_UFW_and_firewalld_ZH#4. Docker 会绕过 UFW\|防火墙 §4]] |
| `getent` 和 `dig` 的结果不一致 | [[Ubuntu_DNS_Resolver_Configuration_ZH#4. 检查与排错\|DNS §4]] |
| SSH 密钥登录无声无息地失败 | [[Linux_SSH_Client_and_Server_ZH#1. 密钥与免密登录\|SSH §1]] |
| 端口已被占用 | [[Linux_Processes_and_Ports_ZH#2. 哪个进程占用了端口\|进程 §2]] |
| 接外接显示器时合盖，笔记本不挂起 | [[Ubuntu_Lid_Close_Suspend_External_Monitor_ZH#1. 问题\|合盖 §1]] |
| 无法连接网络 | [[Linux_Network_Troubleshooting_ZH#3. 按顺序缩小故障范围\|网络排错 §3]] |

## 4. 尚未编写

我在 2026-10-16 的笔记中计划了一份 Emacs 的 Markdown 配置，要求：

1. 显示代码块时标出其编程语言，
2. 在源码块中用 `C-c C-c` 执行，
3. 使用 markdown-babel 包，
4. 把 `bash` 加到 `sh` 中（让 `bash` 代码块像 shell 代码块一样运行）。
