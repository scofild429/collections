---
title: "VII-A-02 Hostname and Users"
permalink: notes/linux_handbook/linux_hostname_and_users_en
---

[[linux-hostname-and-users_zh|VII-A-02 中文版]] · [[systems/linux-administration/index|VII-A Linux administration]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

This page covers three everyday jobs on an Ubuntu machine: renaming it without breaking `sudo`, adding your account to a group, and dealing with the locked root account. Accounts that are managed centrally for many machines at once, with FreeIPA and SSSD, work differently. They're covered in [[linux-identity-sssd-nss-pam_en|VI-I-01 Linux Identity: SSSD, NSS and PAM]].

## 1. Hostname

The **hostname** is the computer's name. You see it in the terminal prompt and in log files.

```bash
hostnamectl                               # show
sudo hostnamectl set-hostname NEWNAME     # change
```

After you change it, also change the `127.0.1.1` line in `/etc/hosts` to the new name. `/etc/hosts` is a small file that tells the computer which names belong to which addresses, including its own. If you forget, `sudo` warns *"unable to resolve host"* and some tools hang for a while before they carry on.

## 2. Users, groups and root

A **group** is a named set of user accounts. Linux uses groups to decide who may do what. **root** is the administrator account that may do anything, and `sudo` lets your own account run one command as root.

```bash
sudo -i                                   # root shell; the usual way on Ubuntu
sudo usermod -aG GROUP "$USER"            # add yourself to a group (log in again to apply)
sudo passwd root                          # give root a password (unlocks direct root login)
sudo passwd -l root                       # lock it again
```

Ubuntu locks the root password on purpose. `sudo` is enough for almost everything, so you rarely need to unlock it.
