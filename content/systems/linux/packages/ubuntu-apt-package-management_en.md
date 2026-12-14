---
title: "VII.D.01 APT Package Management"
permalink: notes/linux_handbook/ubuntu_apt_package_management_en
---

[[ubuntu-apt-package-management_zh|VII.D.01 中文版]] · [[systems/linux/packages/index|VII.D.00 Package management]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Installing, inspecting and removing software with APT on Ubuntu, and what to do when APT reports a lock error or a half-finished installation. Drivers have their own tool: [[ubuntu-nvidia-drivers_en|VII.C.02 NVIDIA Drivers]]. Python command-line applications are installed with [[ubuntu-pipx-python-applications_en|VII.D.02 pipx]].

## 1. Everyday commands

```bash
sudo apt update && sudo apt upgrade      # refresh package lists, upgrade everything
apt search KEYWORD
apt show PACKAGE
sudo apt install PACKAGE
sudo apt install ./downloaded.deb        # local .deb, resolves its dependencies
apt list --installed | grep NAME
dpkg -S /usr/bin/dig                     # which package owns a file
dpkg -L PACKAGE                          # files installed by a package
sudo apt remove PACKAGE                  # keep config files
sudo apt purge PACKAGE                   # also delete system config files
sudo apt autoremove                      # remove no-longer-needed dependencies
```

## 2. Lock errors

*"Could not get lock /var/lib/dpkg/lock-frontend"* means another package operation is running, often the automatic updater (`unattended-upgrades`) or the Software app. Wait for it; **never delete the lock files**.

```bash
sudo lsof /var/lib/dpkg/lock-frontend    # who holds the lock
```

## 3. Interrupted installs and broken dependencies

```mermaid
flowchart TD
  E["APT error"] --> L{"'Could not get lock'?"}
  L -->|yes| W["Another package job runs:<br/>find it with lsof, wait (§2)"]
  L -->|no| I["Interrupted install or broken dependencies"]
  I --> C["sudo dpkg --configure -a"]
  C --> F["sudo apt --fix-broken install"]
```

```bash
sudo dpkg --configure -a                 # finish configuring half-installed packages
sudo apt --fix-broken install            # resolve missing dependencies
```
