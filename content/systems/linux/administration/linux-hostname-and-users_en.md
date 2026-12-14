---
title: "Hostname, Users and the Root Account"
permalink: notes/linux_handbook/linux_hostname_and_users_en
---

[[linux-hostname-and-users_zh|中文版]] · [[systems/linux/administration/index|Linux administration]] · [[linux-handbook-overview_en|Linux Handbook]]

Renaming the machine without breaking `sudo`, adding yourself to groups, and handling Ubuntu's locked root account. Centrally managed users (FreeIPA, SSSD) are a different topic, covered in [[linux-identity-sssd-nss-pam_en|Linux Identity: SSSD, NSS and PAM]].

## 1. Hostname

```bash
hostnamectl                               # show
sudo hostnamectl set-hostname NEWNAME     # change
```

Also update the `127.0.1.1` line in `/etc/hosts` to the new name. Otherwise `sudo` warns *"unable to resolve host"* and some tools stall.

## 2. Users, groups and root

```bash
sudo -i                                   # root shell; the usual way on Ubuntu
sudo usermod -aG GROUP "$USER"            # add yourself to a group (log in again to apply)
sudo passwd root                          # give root a password (unlocks direct root login)
sudo passwd -l root                       # lock it again
```

Ubuntu ships with the root password locked on purpose; `sudo` is enough for almost everything.
