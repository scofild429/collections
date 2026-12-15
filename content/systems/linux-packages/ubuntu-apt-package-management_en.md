---
title: "VII-D-01 APT Packages"
permalink: notes/linux_handbook/ubuntu_apt_package_management_en
---

[[ubuntu-apt-package-management_zh|VII-D-01 中文版]] · [[systems/linux-packages/index|VII-D Package management]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

On Ubuntu, most software comes as **packages** from an online catalog, and **APT** is the tool that installs, updates and removes them. Think of it as an app store you use from the terminal. This page covers the everyday commands and what to do when APT says it's locked or an install was left half done. Graphics drivers have their own tool, see [[ubuntu-nvidia-drivers_en|VII-C-02 NVIDIA Drivers]]. Python command-line programs are better installed with [[ubuntu-pipx-python-applications_en|VII-D-02 pipx]].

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

A **dependency** is another package that a program needs in order to run. APT installs dependencies for you, and `autoremove` cleans up the ones nothing uses any more.

## 2. Lock errors

*"Could not get lock /var/lib/dpkg/lock-frontend"* means another install or update is already running. Often it's the automatic updater (`unattended-upgrades`) or the Software app. Wait for it to finish. **Never delete the lock files**, because two installs running at once can damage the system.

```bash
sudo lsof /var/lib/dpkg/lock-frontend    # who holds the lock
```

## 3. Interrupted installs and broken dependencies

If an install was stopped halfway, for example by a crash or a closed terminal, some packages are left half set up. Follow the chart, then run the two commands in order:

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
