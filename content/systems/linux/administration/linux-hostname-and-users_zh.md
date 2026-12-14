---
title: "VII.A.02 主机名、用户与 root 账户"
unlisted: true
permalink: notes/linux_handbook/linux_hostname_and_users_zh
---

[[linux-hostname-and-users_en|VII.A.02 English]] · [[systems/linux/administration/index|VII.A.00 Linux 系统管理]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

本篇介绍如何修改主机名而不弄坏 `sudo`、如何把自己加入用户组，以及如何对待 Ubuntu 默认锁定的 root 账户。集中管理的用户（FreeIPA、SSSD）是另一个主题，见 [[linux-identity-sssd-nss-pam_zh|VI.I.01 Linux 身份：SSSD、NSS 与 PAM]]。

## 1. 主机名

```bash
hostnamectl                               # 查看
sudo hostnamectl set-hostname NEWNAME     # 修改
```

同时把 `/etc/hosts` 中 `127.0.1.1` 那一行改成新名字。否则 `sudo` 会警告 *“unable to resolve host”*，一些工具也会卡住。

## 2. 用户、组与 root

```bash
sudo -i                                   # root shell；Ubuntu 上的常规做法
sudo usermod -aG GROUP "$USER"            # 把自己加入某个组（重新登录后生效）
sudo passwd root                          # 给 root 设置密码（解锁 root 直接登录）
sudo passwd -l root                       # 再次锁定
```

Ubuntu 有意锁定了 root 密码；几乎所有事情用 `sudo` 就够了。
