---
title: "VII-D-01 APT 软件包管理"
unlisted: true
permalink: notes/linux_handbook/ubuntu_apt_package_management_zh
---

[[ubuntu-apt-package-management_en|VII-D-01 English]] · [[systems/linux-packages/index|VII-D 软件包管理]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

在 Ubuntu 上，大多数软件以 **软件包**（package）的形式来自一个在线目录，**APT** 就是用来安装、更新和删除它们的工具。可以把它想成一个在终端里用的应用商店。这一篇讲日常命令，以及 APT 提示被锁定、或者安装中途中断时该怎么办。显卡驱动有自己的工具，见[[ubuntu-nvidia-drivers_zh|VII-C-02 NVIDIA 驱动]]。Python 命令行程序最好用 [[ubuntu-pipx-python-applications_zh|VII-D-02 pipx]] 安装。

## 1. 日常命令

```bash
sudo apt update && sudo apt upgrade      # 刷新软件包列表，升级所有软件
apt search KEYWORD
apt show PACKAGE
sudo apt install PACKAGE
sudo apt install ./downloaded.deb        # 本地 .deb，会解决其依赖
apt list --installed | grep NAME
dpkg -S /usr/bin/dig                     # 某个文件属于哪个软件包
dpkg -L PACKAGE                          # 软件包安装了哪些文件
sudo apt remove PACKAGE                  # 保留配置文件
sudo apt purge PACKAGE                   # 同时删除系统配置文件
sudo apt autoremove                      # 删除不再需要的依赖
```

**依赖**（dependency）是一个程序运行时需要的其他软件包。APT 会帮你安装依赖，`autoremove` 会清除不再被任何程序使用的依赖。

## 2. 锁错误

*“Could not get lock /var/lib/dpkg/lock-frontend”*（无法获取锁）表示另一个安装或更新正在进行，常常是自动更新程序（`unattended-upgrades`）或“软件”应用。等它完成。**绝不要删除锁文件**，因为两个安装同时进行可能会损坏系统。

```bash
sudo lsof /var/lib/dpkg/lock-frontend    # 谁持有这把锁
```

## 3. 中断的安装与损坏的依赖

如果安装中途被打断，比如系统崩溃或者终端被关闭，有些软件包就会只安装了一半。先按流程图判断，然后依次运行这两条命令：

```mermaid
flowchart TD
  E["APT 报错"] --> L{"是 'Could not get lock'？"}
  L -->|是| W["另一个软件包任务正在运行：<br/>用 lsof 找到它，等待（第 2 节）"]
  L -->|否| I["安装中断或依赖损坏"]
  I --> C["sudo dpkg --configure -a"]
  C --> F["sudo apt --fix-broken install"]
```

```bash
sudo dpkg --configure -a                 # 完成半安装软件包的配置
sudo apt --fix-broken install            # 解决缺失的依赖
```
