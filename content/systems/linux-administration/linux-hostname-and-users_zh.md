---
title: "VII-A-02 主机名与用户"
unlisted: true
permalink: notes/linux_handbook/linux_hostname_and_users_zh
---

[[linux-hostname-and-users_en|VII-A-02 English]] · [[systems/linux-administration/index|VII-A Linux 系统管理]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

这一篇讲 Ubuntu 电脑上的三件日常小事：修改电脑的名字而不破坏 `sudo`、把自己的账户加进一个用户组，以及怎样对待被锁定的 root 账户。如果账户是用 FreeIPA 和 SSSD 在很多台机器上统一管理的，做法就不一样了，见 [[linux-identity-sssd-nss-pam_zh|VI-I-01 Linux 身份：SSSD、NSS 与 PAM]]。

## 1. 主机名

**主机名**（hostname）就是电脑的名字。你会在终端提示符和日志文件里看到它。

```bash
hostnamectl                               # 查看
sudo hostnamectl set-hostname NEWNAME     # 修改
```

改完之后，还要把 `/etc/hosts` 里 `127.0.1.1` 那一行也改成新名字。`/etc/hosts` 是一个小文件，告诉电脑哪些名字对应哪些地址，也包括它自己的名字。如果忘了改，`sudo` 会警告 *“unable to resolve host”*（无法解析主机名），一些工具也会卡住一段时间才继续。

## 2. 用户、组与 root

**用户组**（group）是一组有名字的用户账户，Linux 用它来决定谁能做什么。**root** 是什么都能做的管理员账户，`sudo` 让你用自己的账户以 root 身份运行一条命令。

```bash
sudo -i                                   # root shell；Ubuntu 上的常规做法
sudo usermod -aG GROUP "$USER"            # 把自己加入某个组（重新登录后生效）
sudo passwd root                          # 给 root 设置密码（解锁 root 直接登录）
sudo passwd -l root                       # 再次锁定
```

Ubuntu 有意锁定了 root 密码。几乎所有事情用 `sudo` 就够了，所以你很少需要解锁它。
